/*
 * o181 unit-tier harness (test copy only, never the shared tree).
 * Drives the stock AsyncStreamingInputPlus over a real loopback socket. The private `queue` is swapped,
 * by reflection, for a LinkedBlockingQueue subclass of a chosen capacity that records the bytes and
 * elements it holds (the operand of the check at AsyncStreamingInputPlus.java:75).
 */
package org.apache.cassandra.net;

import java.io.OutputStream;
import java.lang.reflect.Field;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.locks.LockSupport;

import org.junit.Assert;
import org.junit.Assume;
import org.junit.Test;

import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.buffer.UnpooledByteBufAllocator;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.FixedRecvByteBufAllocator;
import io.netty.channel.RecvByteBufAllocator;
import io.netty.channel.epoll.Epoll;
import io.netty.channel.epoll.EpollEventLoopGroup;
import io.netty.channel.epoll.EpollServerSocketChannel;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.util.ReferenceCountUtil;

public class AsyncStreamingInputPlusCapacityTest
{
    static final int KIB = 1024, MIB = 1024 * KIB;
    static final int DEFAULT_CAP = Integer.MAX_VALUE;   // what newBlockingQueue() gives (BlockingQueues.java:39)
    static final long NO_CONSUMER = -1;                 // nobody calls reBuffer(), so nobody calls channel.read()
    static final long READ_MAX = 65536;                 // AdaptiveRecvByteBufAllocator default maximum (Netty 4.1)

    /** Same queue type as stock, chosen capacity, records the operand of the check at :75. */
    static final class TrackingQueue extends LinkedBlockingQueue<ByteBuf>
    {
        final AtomicLong bytes = new AtomicLong(), maxBytes = new AtomicLong();
        final AtomicInteger maxSize = new AtomicInteger();

        TrackingQueue(int capacity) { super(capacity); }

        @Override
        public boolean offer(ByteBuf b) // AbstractQueue.add -> offer; add throws IllegalStateException("Queue full") on false
        {
            int n = b.readableBytes();
            long q = bytes.addAndGet(n);
            if (!super.offer(b))
            {
                bytes.addAndGet(-n);
                return false;
            }
            maxBytes.accumulateAndGet(q, Math::max);
            if (b != Unpooled.EMPTY_BUFFER)
                maxSize.accumulateAndGet(size(), Math::max);
            return true;
        }

        @Override
        public ByteBuf take() throws InterruptedException
        {
            ByteBuf b = super.take();
            bytes.addAndGet(-b.readableBytes());
            return b;
        }
    }

    static final class Result
    {
        String arm; long maxQueuedBytes; int maxQueueSize; long ise; long maxDirect; long sent; long received;
        public String toString()
        {
            return String.format("O181 arm=%s maxQueuedBytes=%d maxQueueSize=%d ise=%d maxDirectBytes=%d sent=%d received=%d",
                                 arm, maxQueuedBytes, maxQueueSize, ise, maxDirect, sent, received);
        }
    }

    static Result run(String arm, boolean epoll, int capacity, boolean flowControl, long consumerDelayMs,
                      long totalBytes, RecvByteBufAllocator recv) throws Exception
    {
        if (epoll)
            Assume.assumeTrue("epoll not available", Epoll.isAvailable());
        EventLoopGroup boss = epoll ? new EpollEventLoopGroup(1) : new NioEventLoopGroup(1);
        EventLoopGroup worker = epoll ? new EpollEventLoopGroup(1) : new NioEventLoopGroup(1);
        UnpooledByteBufAllocator alloc = new UnpooledByteBufAllocator(true);
        CompletableFuture<AsyncStreamingInputPlus> inF = new CompletableFuture<>();
        CompletableFuture<Channel> chF = new CompletableFuture<>();
        TrackingQueue tq = new TrackingQueue(capacity);
        AtomicLong ise = new AtomicLong(), sent = new AtomicLong(), received = new AtomicLong(), maxDirect = new AtomicLong();
        AtomicBoolean stop = new AtomicBoolean();
        Result r = new Result();
        r.arm = arm + (epoll ? "/epoll" : "/nio");
        Channel server = null;
        try
        {
            ServerBootstrap b = new ServerBootstrap()
                                .group(boss, worker)
                                .channel(epoll ? EpollServerSocketChannel.class : NioServerSocketChannel.class)
                                .childOption(ChannelOption.ALLOCATOR, alloc)
                                .childHandler(new ChannelInitializer<Channel>()
            {
                protected void initChannel(Channel ch) throws Exception
                {
                    if (recv != null)
                        ch.config().setRecvByteBufAllocator(recv);
                    AsyncStreamingInputPlus in = new AsyncStreamingInputPlus(ch); // stock: sets autoRead=false (:62)
                    Field f = AsyncStreamingInputPlus.class.getDeclaredField("queue");
                    f.setAccessible(true);
                    f.set(in, tq);
                    if (!flowControl)
                        ch.config().setAutoRead(true); // positive control: remove read-on-demand
                    ch.pipeline().addLast(new ChannelInboundHandlerAdapter()
                    {
                        public void channelRead(ChannelHandlerContext ctx, Object msg)
                        {
                            // mirrors NettyStreamingChannel.channelRead (NettyStreamingChannel.java:215-219)
                            try
                            {
                                if (!in.append((ByteBuf) msg))
                                    ReferenceCountUtil.release(msg);
                            }
                            catch (IllegalStateException e) // the outcome of :75 when the queue is full
                            {
                                ise.incrementAndGet();
                                ReferenceCountUtil.release(msg);
                            }
                        }
                    });
                    inF.complete(in);
                    chF.complete(ch);
                }
            });
            server = b.bind("127.0.0.1", 0).sync().channel();
            int port = ((InetSocketAddress) server.localAddress()).getPort();

            Thread sampler = new Thread(() -> {
                while (!stop.get())
                {
                    maxDirect.accumulateAndGet(alloc.metric().usedDirectMemory(), Math::max);
                    LockSupport.parkNanos(TimeUnit.MILLISECONDS.toNanos(5));
                }
            }, "o181-sampler");
            sampler.setDaemon(true);
            sampler.start();

            Thread client = new Thread(() -> {
                byte[] chunk = new byte[64 * KIB];
                try (Socket s = new Socket("127.0.0.1", port))
                {
                    OutputStream out = s.getOutputStream();
                    long left = totalBytes;
                    while (left > 0)
                    {
                        int n = (int) Math.min(chunk.length, left);
                        out.write(chunk, 0, n);
                        sent.addAndGet(n);
                        left -= n;
                    }
                    out.flush();
                    s.getInputStream().read(); // hold the socket open until the server side closes
                }
                catch (Exception ignore) { }
            }, "o181-client");
            client.setDaemon(true);
            client.start();

            AsyncStreamingInputPlus in = inF.get(10, TimeUnit.SECONDS);
            Channel ch = chF.get(10, TimeUnit.SECONDS);

            if (consumerDelayMs == NO_CONSUMER)
            {
                // wait until the sender has sent everything or has been stalled for 2 s (max 60 s)
                long last = -1, lastChange = System.nanoTime(), deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(60);
                while (System.nanoTime() < deadline)
                {
                    long s = sent.get();
                    if (s >= totalBytes) break;
                    if (s != last) { last = s; lastChange = System.nanoTime(); }
                    else if (System.nanoTime() - lastChange > TimeUnit.SECONDS.toNanos(2)) break;
                    LockSupport.parkNanos(TimeUnit.MILLISECONDS.toNanos(50));
                }
                LockSupport.parkNanos(TimeUnit.SECONDS.toNanos(1)); // let the event loop deliver what it has read
                ch.close().sync();
                ByteBuf x;
                while ((x = tq.poll()) != null)
                    if (x != Unpooled.EMPTY_BUFFER && x.refCnt() > 0) x.release();
            }
            else
            {
                Thread consumer = new Thread(() -> {
                    try
                    {
                        in.consume(buf -> {
                            int n = buf.remaining();
                            received.addAndGet(n);
                            if (consumerDelayMs > 0)
                                LockSupport.parkNanos(TimeUnit.MILLISECONDS.toNanos(consumerDelayMs));
                            return n;
                        }, totalBytes);
                    }
                    catch (Exception e) { throw new RuntimeException(e); }
                }, "o181-consumer");
                consumer.start();
                consumer.join(TimeUnit.MINUTES.toMillis(5));
                Assert.assertFalse("consumer did not finish in 5 min", consumer.isAlive());
                ch.eventLoop().submit(in::requestClosure).sync();
                in.close();  // drains to the sentinel and releases the current buffer
                ch.close().sync();
            }
            r.maxQueuedBytes = tq.maxBytes.get();
            r.maxQueueSize = tq.maxSize.get();
            r.ise = ise.get();
            r.sent = sent.get();
            r.received = received.get();
        }
        finally
        {
            stop.set(true);
            if (server != null) server.close().sync();
            worker.shutdownGracefully(0, 1, TimeUnit.SECONDS).sync();
            boss.shutdownGracefully(0, 1, TimeUnit.SECONDS).sync();
        }
        r.maxDirect = maxDirect.get();
        System.out.println(r);
        return r;
    }

    // ---- U1: stock capacity, flow control on, consumer speed and volume varied ----
    void u1(boolean epoll) throws Exception
    {
        long[][] grid = { { 0, 256 * MIB }, { 1, 64 * MIB }, { 1, 256 * MIB }, { 10, 64 * MIB } };
        for (long[] g : grid)
        {
            Result r = run("U1-cap=default-flow=on-d=" + g[0] + "ms-T=" + (g[1] / MIB) + "MiB", epoll, DEFAULT_CAP, true, g[0], g[1], null);
            Assert.assertEquals(g[1], r.received);
            Assert.assertEquals(0, r.ise);
            Assert.assertTrue(r.toString(), r.maxQueuedBytes <= 2 * READ_MAX);
            Assert.assertTrue(r.toString(), r.maxQueueSize <= 2);
            Assert.assertTrue(r.toString(), r.maxDirect <= 4 * READ_MAX);
        }
    }
    @Test public void u1Nio() throws Exception { u1(false); }
    @Test public void u1Epoll() throws Exception { u1(true); }

    // ---- U2: the constraint itself varied (capacity 2, 16), flow control on ----
    void u2(boolean epoll) throws Exception
    {
        for (int cap : new int[]{ 2, 16 })
        {
            Result r = run("U2-cap=" + cap + "-flow=on-d=1ms-T=64MiB", epoll, cap, true, 1, 64 * MIB, null);
            Assert.assertEquals(64 * MIB, r.received);
            Assert.assertEquals(r.toString(), 0, r.ise);
            Assert.assertTrue(r.toString(), r.maxQueuedBytes <= 2 * READ_MAX);
        }
    }
    @Test public void u2Nio() throws Exception { u2(false); }
    @Test public void u2Epoll() throws Exception { u2(true); }

    // ---- U3: stock capacity, flow control on, no consumer at all ----
    void u3(boolean epoll) throws Exception
    {
        Result r = run("U3-cap=default-flow=on-noconsumer-T=256MiB", epoll, DEFAULT_CAP, true, NO_CONSUMER, 256 * MIB, null);
        Assert.assertEquals(r.toString(), 0, r.maxQueuedBytes);
        Assert.assertTrue(r.toString(), r.sent < 256 * MIB);
    }
    @Test public void u3Nio() throws Exception { u3(false); }
    @Test public void u3Epoll() throws Exception { u3(true); }

    // ---- P1: positive control, flow control removed, stock capacity, no consumer ----
    void p1(boolean epoll) throws Exception
    {
        Result r = run("P1-cap=default-flow=off-noconsumer-T=256MiB", epoll, DEFAULT_CAP, false, NO_CONSUMER, 256 * MIB, null);
        Assert.assertEquals(r.toString(), 256L * MIB, r.maxQueuedBytes);
        Assert.assertEquals(r.toString(), 0, r.ise);
        Assert.assertTrue(r.toString(), r.maxDirect >= 256L * MIB);
    }
    @Test public void p1Nio() throws Exception { p1(false); }
    @Test public void p1Epoll() throws Exception { p1(true); }

    // ---- P2: positive control for the capacity: flow control removed, capacity 16, no consumer ----
    void p2(boolean epoll) throws Exception
    {
        Result r = run("P2-cap=16-flow=off-noconsumer-T=256MiB", epoll, 16, false, NO_CONSUMER, 256 * MIB, null);
        Assert.assertEquals(r.toString(), 16, r.maxQueueSize);
        Assert.assertTrue(r.toString(), r.ise > 0);
        Assert.assertTrue(r.toString(), r.maxQueuedBytes <= 16 * READ_MAX);
    }
    @Test public void p2Nio() throws Exception { p2(false); }
    @Test public void p2Epoll() throws Exception { p2(true); }

    // ---- U5: flow control on, read size raised to 1 MiB: the bound follows the read size ----
    void u5(boolean epoll) throws Exception
    {
        Result r = run("U5-cap=default-flow=on-d=1ms-T=64MiB-recv=fixed1MiB", epoll, DEFAULT_CAP, true, 1, 64 * MIB,
                       new FixedRecvByteBufAllocator(MIB));
        Assert.assertEquals(64 * MIB, r.received);
        Assert.assertTrue(r.toString(), r.maxQueuedBytes <= 2L * MIB);
    }
    @Test public void u5Nio() throws Exception { u5(false); }
    @Test public void u5Epoll() throws Exception { u5(true); }
}
