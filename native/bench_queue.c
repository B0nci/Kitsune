#include <assert.h>
#include <stdio.h>
#include <time.h>
#include "packet_queue.h"
int main(void) {
    struct rawpacket_queue q;
    struct sockaddr_storage dst = {0};
    unsigned char payload[8] = {0};
    volatile unsigned long long sum = 0;
    rawpacket_queue_init(&q, 64);
    for (unsigned i = 0; i < 64; i++)
        assert(rawpacket_queue(&q, &dst, i, 0, NULL, NULL, payload, sizeof(payload), sizeof(payload), NULL, false));
    clock_t start = clock();
    for (unsigned i = 0; i < 5000000; i++) sum += rawpacket_queue_count(&q);
    clock_t duration = clock() - start;
    assert(sum == 320000000ULL);
    printf("count-only CPU seconds: %.6f\n", (double)duration / CLOCKS_PER_SEC);
    rawpacket_queue_destroy(&q);
}
