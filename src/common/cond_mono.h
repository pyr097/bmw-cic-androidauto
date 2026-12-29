/* Condition variable whose timed waits do not follow the wall clock. The CIC moves that clock (GPS, radio, the user):
 * forward, every wait in course times out at once; backward, it hangs. Returns the clock to compute deadlines with. */
#ifndef COND_MONO_H
#define COND_MONO_H
#include <pthread.h>
#include <time.h>
static clockid_t cond_init_mono(pthread_cond_t *c)
{
    pthread_condattr_t a;
    clockid_t clk = CLOCK_REALTIME;
    if (pthread_condattr_init(&a)) return clk;
    if (!pthread_condattr_setclock(&a, CLOCK_MONOTONIC)) {
        pthread_cond_destroy(c);
        if (!pthread_cond_init(c, &a)) clk = CLOCK_MONOTONIC;
        else pthread_cond_init(c, 0);
    }
    pthread_condattr_destroy(&a);
    return clk;
}
#endif
