/*
 * Stage-4 harness, case highWaterMark-waitForSpace-flushing--autonomous (Cassandra extension order 180).
 * Unit tier B2: drives AsyncStreamingOutputPlus.writeToChannel against a peer that never reads and
 * records the peak in-flight bytes (flushing - flushed) and the networking BufferPool usage delta.
 * Not upstream code; lives outside the repo (~/writeup-ext/out/o180/harness/).
 */
package org.apache.cassandra.net;

import java.lang.reflect.Field;
import java.nio.ByteBuffer;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

import org.junit.Assert;
import org.junit.Test;

import io.netty.bootstrap.Bootstrap;
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.util.ReferenceCountUtil;
import org.apache.cassandra.config.DatabaseDescriptor;
import org.apache.cassandra.streaming.StreamingDataOutputPlus;
import org.apache.cassandra.utils.memory.BufferPools;

public class S4WaterMarkCapTest
{
    static { DatabaseDescriptor.daemonInitialization(); }

    static final int KiB = 1024, MiB = 1024 * 1024;
    static final long N = 64L * MiB;

    static final StreamingDataOutputPlus.RateLimiter NO_LIMIT = new StreamingDataOutputPlus.RateLimiter()
    {
        public void acquire(int bytes) {}
        public boolean isRateLimited() { return false; }
    };

    static final class Result
    {
        long peakInflight, peakPoolDelta, writes; boolean parkedAtEnd, everParked, finished; long elapsedMs;
    }

    static long predictedP(long low, long high, long b)
    {
        long allowed = Math.max(low, high - b);
        return b * (allowed / b + 1);
    }

    static Result run(String id, int low, int high, int b) throws Throwable
    {
        Field flushedField = AsyncChannelOutputPlus.class.getDeclaredField("flushed");
        flushedField.setAccessible(true);

        NioEventLoopGroup group = new NioEventLoopGroup(2);
        AtomicReference<Channel> child = new AtomicReference<>();
        Result r = new Result();
        try
        {
            long baseline = BufferPools.forNetworking().usedSizeInBytes();

            ServerBootstrap sb = new ServerBootstrap()
                                 .group(group)
                                 .channel(NioServerSocketChannel.class)
                                 .option(ChannelOption.SO_RCVBUF, 4096)
                                 .childOption(ChannelOption.AUTO_READ, false)
                                 .childHandler(new ChannelInitializer<SocketChannel>()
                                 {
                                     protected void initChannel(SocketChannel ch)
                                     {
                                         child.set(ch);
                                         ch.pipeline().addLast(new ChannelInboundHandlerAdapter()
                                         {
                                             public void channelRead(ChannelHandlerContext ctx, Object msg)
                                             {
                                                 ReferenceCountUtil.release(msg);
                                             }
                                         });
                                     }
                                 });
            Channel server = sb.bind("127.0.0.1", 0).sync().channel();

            Bootstrap cb = new Bootstrap()
                           .group(group)
                           .channel(NioSocketChannel.class)
                           .option(ChannelOption.WRITE_BUFFER_WATER_MARK, new WriteBufferWaterMark(low, high))
                           .option(ChannelOption.SO_SNDBUF, 4096)
                           .option(ChannelOption.TCP_NODELAY, true)
                           .handler(new ChannelInboundHandlerAdapter());
            Channel client = cb.connect(server.localAddress()).sync().channel();
            long t0 = System.currentTimeMillis();
            while (child.get() == null && System.currentTimeMillis() - t0 < 5000)
                Thread.sleep(1);
            Assert.assertNotNull("server never accepted", child.get());

            AsyncStreamingOutputPlus out = new AsyncStreamingOutputPlus(client);
            Assert.assertEquals(low, out.defaultLowWaterMark);
            Assert.assertEquals(high, out.defaultHighWaterMark);

            final long chunks = N / b;
            final long[] done = { 0 };
            final Throwable[] err = { null };
            Thread writer = new Thread(() -> {
                try
                {
                    for (long i = 0; i < chunks; i++)
                    {
                        out.writeToChannel(alloc -> {
                            ByteBuffer bb = alloc.get(b);
                            bb.position(b);
                            bb.flip();
                        }, NO_LIMIT);
                        done[0] = i + 1;
                    }
                }
                catch (Throwable t) { err[0] = t; }
            }, "s4-writer-" + id);
            writer.setDaemon(true);

            long start = System.currentTimeMillis();
            writer.start();

            long lastFlushing = -1, lastChange = System.currentTimeMillis();
            boolean parked = false;
            long finishedAt = -1;
            while (true)
            {
                long flushing = out.flushed();
                long flushed = flushedField.getLong(out);
                long inflight = flushing - flushed;
                long pool = BufferPools.forNetworking().usedSizeInBytes() - baseline;
                if (inflight > r.peakInflight) r.peakInflight = inflight;
                if (pool > r.peakPoolDelta) r.peakPoolDelta = pool;

                long now = System.currentTimeMillis();
                if (flushing != lastFlushing) { lastFlushing = flushing; lastChange = now; }

                parked = false;
                if (writer.getState() == Thread.State.WAITING)
                {
                    for (StackTraceElement e : writer.getStackTrace())
                        if (e.getMethodName().equals("parkUntilFlushed")) { parked = true; break; }
                }
                if (parked) r.everParked = true;

                if (!writer.isAlive())
                {
                    if (finishedAt < 0) finishedAt = now;
                    if (now - finishedAt >= 200) { r.finished = true; break; }   // sample the final plateau a little longer
                }
                else if (parked && now - lastChange >= 500)
                    break;
                if (now - start > 60_000)
                    break;
                TimeUnit.MILLISECONDS.sleep(1);
            }
            r.parkedAtEnd = parked;
            r.writes = done[0];
            r.elapsedMs = System.currentTimeMillis() - start;

            System.out.printf("S4UNIT %s %d %d %d %d %d %d %s everParked=%s finished=%s writes=%d elapsedMs=%d predictedP=%d err=%s%n",
                              id, low, high, b, N, r.peakInflight, r.peakPoolDelta, r.parkedAtEnd ? "yes" : "no",
                              r.everParked, r.finished, r.writes, r.elapsedMs, predictedP(low, high, b), err[0]);

            // release the peer and drain
            child.get().config().setAutoRead(true);
            child.get().read();
            writer.join(60_000);
            out.close();
            client.close().sync();
            child.get().close().sync();
            server.close().sync();
            if (err[0] != null) throw err[0];
        }
        finally
        {
            group.shutdownGracefully(0, 1, TimeUnit.SECONDS).sync();
        }
        return r;
    }

    static void checkBounded(String id, int low, int high, int b) throws Throwable
    {
        Result r = run(id, low, high, b);
        long P = predictedP(low, high, b);
        Assert.assertTrue(id + " peakInflight " + r.peakInflight + " < P " + P, r.peakInflight >= P);
        Assert.assertTrue(id + " peakInflight " + r.peakInflight + " > P+8K", r.peakInflight <= P + 8 * KiB);
        Assert.assertTrue(id + " writer not parked at plateau", r.parkedAtEnd);
        Assert.assertTrue(id + " pool delta " + r.peakPoolDelta + " outside P+-128K", Math.abs(r.peakPoolDelta - P) <= 128 * KiB);
    }

    @Test public void w1() throws Throwable { checkBounded("W1", 8 * KiB, 16 * KiB, 64 * KiB); }
    @Test public void w2() throws Throwable { checkBounded("W2", 32 * KiB, 64 * KiB, 64 * KiB); }
    @Test public void w3() throws Throwable { checkBounded("W3", 256 * KiB, 512 * KiB, 64 * KiB); }
    @Test public void w4() throws Throwable { checkBounded("W4", 1 * MiB, 2 * MiB, 64 * KiB); }
    @Test public void w5() throws Throwable { checkBounded("W5", 4 * MiB, 16 * MiB, 64 * KiB); }
    @Test public void w6() throws Throwable { checkBounded("W6", 96 * KiB, 104 * KiB, 16 * KiB); }

    @Test public void c() throws Throwable
    {
        Result r = run("C", 0, Integer.MAX_VALUE, 64 * KiB);
        Assert.assertTrue("C peakInflight " + r.peakInflight, r.peakInflight >= 63L * MiB);
        Assert.assertTrue("C pool delta " + r.peakPoolDelta, r.peakPoolDelta >= 63L * MiB);
        Assert.assertFalse("C writer parked", r.everParked);
        Assert.assertTrue("C writer did not finish", r.finished);
    }
}
