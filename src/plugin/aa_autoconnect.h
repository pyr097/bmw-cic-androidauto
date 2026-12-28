#ifndef AA_AUTOCONNECT_H
#define AA_AUTOCONNECT_H
/* Timing policy for the auxiliary thread. Unsigned subtraction tolerates
 * monotonic millisecond wrap. No USB polling until the boot gate has opened, except to see the
 * phone unplug while an interrupted start is being sat out. */
struct AaAuto {
    unsigned start, sample, last_idle, quiet, since, last_end, failed_at;
    int sampled, ready, calm, device, cooling, failures, watch_errors, paused, held;
    void init(unsigned now) {
        start = sample = now; last_idle = quiet = since = last_end = failed_at = 0;
        sampled = ready = calm = device = cooling = failures = watch_errors = paused = held = 0;
    }
    bool boot(unsigned now, int idle_ms) {
        if (ready) return true;
        unsigned elapsed = now - sample;
        if (elapsed < 1000) return false;
        sample = now;
        unsigned delta = (unsigned)idle_ms - last_idle;
        last_idle = (unsigned)idle_ms;
        if (idle_ms < 0 || !sampled || elapsed > 2500 || delta > elapsed + 100 || delta < elapsed * 2 / 5)
            quiet = 0;
        else quiet += elapsed;
        sampled = idle_ms >= 0;
        /* A manual Connect goes on after 5 s of calm: 15 s made it wait more than a minute (car 2026-12-25). */
        if (now - start >= 30000 && quiet >= 5000u) calm = 1;
        /* Automatic start, 15 s of calm: 5 s can be the pause between two loading phases (car 2026-12-24, red screen right
         * after an automatic start). A CIC that is never that calm gets 5 s after two minutes. */
        if ((now - start >= 30000 && quiet >= (now - start < 120000 ? 15000u : 5000u)) ||
            (now - start >= 60000 && idle_ms < 0)) ready = 1;
        return ready != 0;
    }
    void reset_watch() { device = watch_errors = 0; }
    void ended(unsigned now, bool shown, bool automatic, bool lost, bool wireless = false) {
        last_end = now; cooling = 1; device = 0;
        if (shown || !automatic) failures = 0;
        else ++failures;
        paused = failures >= 2 || (shown && !lost);
        held = wireless;
    }
    /* A few failures retry after 10 s; after that once a minute, never for good: a transient
     * io-usb outage must not leave Autoconnect silently off while its setting is on. */
    bool can_watch(unsigned now) const {
        return !watch_errors || now - failed_at >= (watch_errors < 3 ? 10000u : 60000u);
    }
    bool observe(unsigned now, int token, bool recovering) {
        if (token < 0) { ++watch_errors; failed_at = now; device = 0; return false; }
        watch_errors = 0;
        /* An unplugged cable is the user's word for "start again". A Wi-Fi connection also goes at the end of every
         * session and the phone is called again at once: it would undo the phone's own Exit. A cable or Connect does it. */
        if (held && (token & 0x40000000) == 0 && token) held = paused = failures = 0;
        if (!token) { device = 0; if (!held) paused = failures = 0; return false; }
        if (device != token) { device = token; since = now; return false; }
        if (paused || (cooling && now - last_end < 5000)) return false;
        return now - since >= (recovering ? 6000u : 2000u);
    }
};
#endif
