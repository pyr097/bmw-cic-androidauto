/* The second transport next to USB: Android Auto over Wi-Fi with a TP-Link Archer T2UB Nano.
 *
 * aawifi (its own process, GPL-3.0) drives the stick and owns the phone's TCP connection. Here is only the client side
 * of its message protocol (aw_ipc.h, MIT): claim the connection, then one message per read or write. Everything above
 * (version request, TLS, channels) is the same as on the cable.
 *
 * No time limit of our own around MsgSend: aawifi answers AW_RECV within the given timeout, and closes a connection
 * whose client got no answer for 15 s. If the process dies, the kernel ends the call with an error. */
#include <errno.h>
#include <fcntl.h>
#include <pthread.h>
#include <signal.h>
#include <string.h>
#include <sys/types.h>
#include <sys/neutrino.h>
#include <unistd.h>
#include "aa_wifi.h"
#include "aw_ipc.h"

#define CLAIM_TRIES 8

static int g_coid = -1;
static unsigned g_gen;                 /* the claimed connection */
static aa_log_fn g_lg;

int aa_wifi_on(void) { return access(AW_ON_FILE, F_OK) == 0; }

static const char *number(const char *p, unsigned long *v)
{
    while (*p == ' ') ++p;
    if (*p < '0' || *p > '9') return 0;
    for (*v = 0; *p >= '0' && *p <= '9'; ++p) *v = *v * 10 + (unsigned long)(*p - '0');
    return p;
}
/* AW_IPC_FILE, "<pid> <chid> <state> <generation>". Also from HmiMain's HMI thread: reads a RAM file, sends nothing.
 * 1: that file says `state`. One left by an aawifi that is gone does not count. */
static int in_state(unsigned long state, int *pid, int *chid, unsigned *gen)
{
    char b[64];
    const char *p = b;
    unsigned long v[4];
    int fd, n, i;
    if (!aa_wifi_on()) return 0;
    fd = open(AW_IPC_FILE, O_RDONLY);
    if (fd < 0) return 0;
    n = read(fd, b, sizeof b - 1);
    close(fd);
    if (n <= 0) return 0;
    b[n] = 0;
    for (i = 0; i < 4; ++i) if (!(p = number(p, &v[i]))) return 0;
    if (v[2] != state || !v[0] || kill((pid_t)v[0], 0) != 0) return 0;
    *pid = (int)v[0]; *chid = (int)v[1]; *gen = (unsigned)v[3];
    return 1;
}
static int waiting(int *pid, int *chid, unsigned *gen) { return in_state(AW_ST_READY, pid, chid, gen); }
int aa_wifi_starting(void)
{
    int pid, chid;
    unsigned gen;
    return in_state(AW_ST_STARTING, &pid, &chid, &gen);
}
int aa_wifi_token(void)
{
    int pid, chid;
    unsigned gen;
    return waiting(&pid, &chid, &gen) ? (int)(AA_WIFI_TOKEN | (gen & 0x0fffffffu)) : 0;
}

static int request(int type, int a, int b, const void *data, int len, void *reply, int size)
{
    struct aw_req q;
    iov_t s[2], r[1];
    memset(&q, 0, sizeof q);
    q.type = (unsigned short)type; q.a = a; q.b = b; q.gen = g_gen;
    SETIOV(&s[0], &q, sizeof q);
    SETIOV(&s[1], data, len);
    SETIOV(&r[0], reply, size);
    return MsgSendv(g_coid, s, len ? 2 : 1, r, size ? 1 : 0);
}

static int w_recv(void *ctx, unsigned char *b, int n, int timeout_ms)
{
    int r;
    (void)ctx;
    if (g_coid < 0) return -1;
    if (n > AW_MAX_DATA) n = AW_MAX_DATA;
    if (n <= 0) return 0;
    r = request(AW_RECV, n, timeout_ms > 0 ? timeout_ms : 0, 0, 0, b, n);
    if (r < 0) { if (g_lg) g_lg("WIFI receive: the phone left"); return -1; }
    return r > n ? n : r;
}
static int w_send(void *ctx, const unsigned char *b, int n)
{
    int off = 0;
    (void)ctx;
    if (g_coid < 0) return -1;
    while (off < n) {
        int k = n - off > AW_MAX_DATA ? AW_MAX_DATA : n - off;
        if (request(AW_SEND, k, 0, b + off, k, 0, 0) != k) { if (g_lg) g_lg("WIFI send failed"); return -1; }
        off += k;
    }
    return n;
}

int aa_wifi_open(aa_log_fn lg, aa_transport_t *t)
{
    int i, pid, chid;
    g_lg = lg;
    aa_wifi_close();
    for (i = 0; i < CLAIM_TRIES; ++i) {
        if (i) usleep(250000);
        if (!waiting(&pid, &chid, &g_gen)) continue;   /* the phone may be opening a new connection */
        g_coid = ConnectAttach(0, pid, chid, _NTO_SIDE_CHANNEL, 0);
        if (g_coid == -1) { lg("WIFI connection %u: no channel to aawifi (errno %d)", g_gen, errno); continue; }
        errno = 0;
        if (request(AW_CLAIM, 0, 0, 0, 0, 0, 0) == 0) {
            lg("WIFI phone connection %u taken", g_gen);
            t->ctx = 0; t->send = w_send; t->recv = w_recv;
            return 0;
        }
        lg("WIFI connection %u not taken (errno %d, try %d)", g_gen, errno, i + 1);
        ConnectDetach(g_coid); g_coid = -1;
    }
    return -1;
}
void aa_wifi_close(void)
{
    if (g_coid < 0) return;
    (void)request(AW_CLOSE, 0, 0, 0, 0, 0, 0);
    ConnectDetach(g_coid); g_coid = -1;
    if (g_lg) g_lg("WIFI session closed");
}
