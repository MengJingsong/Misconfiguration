package org.apache.cassandra.cache;

// o145 stage-4 instrument check (not part of the design): the B2e BMRule, applied to one direct
// RefCountedMemory.copy call, must count at least once. Shows that COPIES = 0 in part 2 is not a blind rule.
import java.util.concurrent.atomic.AtomicLong;
import org.junit.*;
import org.junit.runner.RunWith;
import org.jboss.byteman.contrib.bmunit.BMRule;
import org.jboss.byteman.contrib.bmunit.BMUnitRunner;
import org.apache.cassandra.config.DatabaseDescriptor;
import org.apache.cassandra.io.util.Memory;
import static org.junit.Assert.*;

@RunWith(BMUnitRunner.class)
public class RcmRuleCheckO145Test
{
    public static final AtomicLong COPIES = new AtomicLong();

    @BeforeClass public static void init() { DatabaseDescriptor.daemonInitialization(); }

    @Test
    @BMRule(name = "o145-count-copy",
            targetClass = "org.apache.cassandra.cache.RefCountedMemory",
            targetMethod = "copy(long)",
            targetLocation = "AT ENTRY",
            action = "org.apache.cassandra.cache.RcmRuleCheckO145Test.COPIES.incrementAndGet()")
    public void ruleCountsADirectCopy() throws Exception
    {
        RefCountedMemory src = new RefCountedMemory(1 << 20);
        COPIES.set(0);
        RefCountedMemory c = src.copy(1 << 20);
        System.out.println("O145 check direct copy: copies=" + COPIES.get() + " size=" + c.size());
        Memory m = src;                       // through the Memory-typed bridge, as a virtual call would
        Memory c2 = m.copy(4096);
        System.out.println("O145 check bridge copy: copies=" + COPIES.get() + " size=" + c2.size());
        c.unreference(); ((RefCountedMemory) c2).unreference(); src.unreference();
        assertTrue(COPIES.get() >= 2);
    }
}
