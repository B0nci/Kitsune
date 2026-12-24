#include <assert.h>
#include <string.h>
#include <stdio.h>
#include "packet_queue.h"

static void run_cycle(unsigned max_packets)
{
    struct rawpacket_queue q;
    struct sockaddr_storage dst = {0};
    unsigned char bytes[8] = {0};
    const unsigned limit = max_packets ? max_packets : 64;
    rawpacket_queue_init(&q, max_packets);
    assert(rawpacket_queue_empty(&q));
    assert(rawpacket_queue_count(&q) == 0);
    for (unsigned i = 0; i < limit; ++i) {
        bytes[0] = (unsigned char)i;
        assert(rawpacket_queue(&q, &dst, i, 0, NULL, NULL, bytes, sizeof(bytes), sizeof(bytes), NULL, false));
        assert(rawpacket_queue_count(&q) == i + 1);
    }
    if (max_packets) {
        assert(!rawpacket_queue(&q, &dst, 999, 0, NULL, NULL, bytes, sizeof(bytes), sizeof(bytes), NULL, false));
        assert(rawpacket_queue_count(&q) == limit);
    }
    for (unsigned i = 0; i < limit; ++i) {
        struct rawpacket *rp = rawpacket_dequeue(&q);
        assert(rp && rp->fwmark_orig == i && rp->packet[0] == (unsigned char)i);
        assert(rp->len == sizeof(bytes));
        assert(rawpacket_queue_count(&q) == limit - i - 1);
        rawpacket_free(rp);
    }
    assert(!rawpacket_dequeue(&q));
    assert(rawpacket_queue_empty(&q));
    assert(rawpacket_queue_count(&q) == 0);
    assert(rawpacket_queue(&q, &dst, 0, 0, NULL, NULL, bytes, sizeof(bytes), sizeof(bytes), NULL, false));
    rawpacket_queue_destroy(&q);
    assert(rawpacket_queue_empty(&q) && rawpacket_queue_count(&q) == 0);
}

int main(void)
{
    for (unsigned i = 0; i < 100; ++i) { run_cycle(1); run_cycle(64); run_cycle(0); }
    struct old_queue_layout { struct rawpacket_tailhead q; unsigned max_packets; };
    printf("PASS: queue FIFO, cap, count, destruction; old/new struct size %zu/%zu bytes\n", sizeof(struct old_queue_layout), sizeof(struct rawpacket_queue));
    return 0;
}
