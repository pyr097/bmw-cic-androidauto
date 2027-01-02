"""aawifi's own main program (aw_main.c) with stand-ins for the dongle and QNX's messages and real TCP sockets: what it
publishes while the stick starts, one phone connection claimed, read, written and closed, and the switch."""
from pathlib import Path
import subprocess
import tempfile

src = Path(__file__).resolve().parents[2] / "third_party/aawifi/src"
neutrino = r"""
#include <stddef.h>
int ChannelCreate(unsigned); int MsgReceive(int, void *, int, void *); int MsgReply(int, int, const void *, int); int MsgError(int, int);
"""
code = r"""
#define main aawifi_main
#include "aw_main.c"
#undef main
#include <assert.h>
#include <netinet/in.h>
#include <sys/socket.h>
#include <sys/time.h>
/* ---- the dongle: opens after `open_ms`, unless the switch goes off ---- */
static volatile int open_ms, opens, cancelled, plugged = 1, fail_open; static struct { int x; } dummy;
int cp_rtl_qnx_probe(int ms) { (void)ms; return plugged; } const char *cp_rtl_qnx_seen(void) { return "USB works, no device on it"; }
struct cp_rtl_qnx *cp_rtl_qnx_open(int64_t until, int (*stop)(void), struct rtl_usb **w, struct bt_hci_usb **b) {
    int i; assert(until > mono_ms() + 14000 && stop); ++opens;
    for (i = 0; i < open_ms / 10; ++i) { if (stop()) { ++cancelled; return 0; } sleep_ms(10); }
    if (fail_open) return 0;
    *w = (void *)&dummy; *b = (void *)&dummy; return (void *)&dummy; }
void cp_rtl_qnx_close(struct cp_rtl_qnx *r) { assert(r); }
struct cp_wireless *cp_wireless_start(struct rtl_usb *w, struct bt_hci_usb *b, const struct cp_wireless_cfg *c) { assert(w && b && c->channel == 36); return (void *)&dummy; }
void cp_wireless_stop(struct cp_wireless *w) { (void)w; } const char *cp_wireless_failed_step(void) { return ""; }
int cp_wireless_dongle_gone(const struct cp_wireless *w) { (void)w; return !plugged; } void cp_wireless_clear_manual_disconnect(struct cp_wireless *w) { (void)w; }
static int headset = -1; void cp_wireless_headset(struct cp_wireless *w, int want) { (void)w; headset = want; }
int cp_wireless_page_phone(struct cp_wireless *w, int first) { (void)w; (void)first; return 0; } int cp_wireless_rotate_if_paired(struct cp_wireless *w) { (void)w; return 0; }
const uint8_t *cp_wireless_bssid(const struct cp_wireless *w) { (void)w; return (const uint8_t *)"123456"; }
const char *cp_wireless_ssid(const struct cp_wireless *w) { (void)w; return "BMW AA"; } const char *cp_wireless_passphrase(const struct cp_wireless *w) { (void)w; return "x"; }
int cp_net_init(void) { return 0; }
/* ---- aw_sock.h on the PC's own sockets ---- */
static int tcp_port;
int aw_sock_listen(int port) { struct sockaddr_in a = {.sin_family = AF_INET}; socklen_t n = sizeof a; int f = socket(AF_INET, SOCK_STREAM, 0); assert(port == AW_TCP_PORT);
    a.sin_addr.s_addr = htonl(INADDR_LOOPBACK); assert(!bind(f, (void *)&a, n) && !listen(f, 1) && !getsockname(f, (void *)&a, &n)); tcp_port = a.sin_port; return f; }
int aw_sock_accept(int f) { return accept(f, 0, 0); }
int aw_sock_recv(int f, void *b, size_t max, int ms) { struct timeval t = {ms / 1000, ms % 1000 * 1000}; int n;
    setsockopt(f, SOL_SOCKET, SO_RCVTIMEO, &t, sizeof t); n = recv(f, b, max, ms > 0 ? 0 : MSG_DONTWAIT); return n > 0 ? n : n == 0 ? -1 : errno == EAGAIN ? 0 : -2; }
int aw_sock_send_all(int f, const void *b, size_t n) { return send(f, b, n, MSG_NOSIGNAL) == (ssize_t)n ? 0 : -1; } void aw_sock_close(int f) { close(f); }
/* ---- one message at a time ---- */
static pthread_mutex_t ml = PTHREAD_MUTEX_INITIALIZER; static pthread_cond_t mc = PTHREAD_COND_INITIALIZER;
static const void *req; static int req_len, answered, answer; static unsigned char rep[AW_MAX_DATA];
int ChannelCreate(unsigned f) { assert(!f); return 7; }
int MsgReceive(int c, void *m, int n, void *i) { int l; assert(c == 7 && !i); pthread_mutex_lock(&ml); while (!req) pthread_cond_wait(&mc, &ml); l = req_len; assert(l <= n); memcpy(m, req, l); req = 0; pthread_mutex_unlock(&ml); return 5; }
int MsgReply(int id, int st, const void *d, int n) { assert(id == 5); pthread_mutex_lock(&ml); if (n) memcpy(rep, d, n); answer = st; answered = 1; pthread_cond_broadcast(&mc); pthread_mutex_unlock(&ml); return 0; }
int MsgError(int id, int e) { return MsgReply(id, -e, 0, 0); }
static int ask(int type, int a, int b, unsigned gen, const char *data) {
    static unsigned char m[sizeof(struct aw_req) + 64]; struct aw_req q = {type, 0, a, b, gen}; int r;
    memcpy(m, &q, sizeof q); if (data) memcpy(m + sizeof q, data, a);
    pthread_mutex_lock(&ml); answered = 0; req = m; req_len = sizeof q + (data ? a : 0); pthread_cond_broadcast(&mc); while (!answered) pthread_cond_wait(&mc, &ml); r = answer; pthread_mutex_unlock(&ml); return r; }
static int published(unsigned *gen) { int p, c, s = -1; unsigned g; FILE *f = fopen(AW_IPC_FILE, "r"); if (!f) return -1; if (fscanf(f, "%d %d %d %u", &p, &c, &s, &g) == 4) { assert(p == getpid() && c == 7); if (gen) *gen = g; } fclose(f); return s; }
static void until(int state) { int i; for (i = 0; i < 1000 && published(0) != state; ++i) sleep_ms(10); if (published(0) != state) { printf("state %d, not %d\n", published(0), state); exit(1); } }
static void *prog(void *a) { (void)a; return (void *)(long)aawifi_main(0, 0); }
static void on(int y) { if (y) fclose(fopen(AW_ON_FILE, "w")); else unlink(AW_ON_FILE); }
/* ---- the phone's Bluetooth channel: what it says comes in pieces, what we answer is kept ---- */
static uint8_t said[4096], heard[4096]; static size_t said_n, said_o, heard_n; static int piece = 3;
static int bt_read(struct cp_stream *s, uint8_t *b, size_t n, int ms) { size_t k = said_n - said_o; (void)s; (void)ms;
    if (!k) return -1; if (k > n) k = n; if (k > (size_t)piece) k = piece; memcpy(b, said + said_o, k); said_o += k; return (int)k; }
static int bt_write(struct cp_stream *s, const uint8_t *b, size_t n) { (void)s; memcpy(heard + heard_n, b, n); heard_n += n; return 0; }
static void say(unsigned id, unsigned n) { uint8_t *p = said + said_n; unsigned i; p[0] = n >> 8; p[1] = n; p[2] = id >> 8; p[3] = id; for (i = 0; i < n; ++i) p[4 + i] = i * 5; said_n += 4 + n; }
static void test_pings(void) {
    struct cp_stream s; struct bt_kept k; int i; memset(&s, 0, sizeof s); s.read = bt_read; s.write = bt_write;
    for (piece = 1; piece < 400; piece += 7) {
        memset(&k, 0, sizeof k); said_n = said_o = heard_n = 0;
        say(8, 6); say(6, 2); say(8, 0); say(3, 900); say(8, 300); say(8, 256);     /* too long to answer: read past */
        while (bt_keep(&s, &k) >= 0) ;
        assert(heard_n == 10 + 4 + 260 && heard[1] == 6 && heard[3] == 9 && heard[4 + 5] == 25 && heard[11] == 0 && heard[13] == 9 && heard[14] == 1 && heard[17] == 9); }
    said_n = said_o = heard_n = 0; say(8, 6); say(2, 0); assert(bt_read_msg(&s, 1000) == 8 && heard_n == 10 && bt_read_msg(&s, 1000) == 2 && heard_n == 10);
    (void)i; }
/* the log starts over when it is full, from its first byte: no hole in front, and not again at the next line */
static void test_log(void) {
    char l[256]; int i; struct stat st; char first[4]; memset(l, 'x', 255); l[255] = 0;
    g_log_fd = open("log", O_RDWR | O_CREAT | O_TRUNC, 0644);
    for (i = 0; i < 5000; ++i) log_sink(l);
    assert(!fstat(g_log_fd, &st) && st.st_size > 0 && st.st_size == (off_t)(5000 - 4097) * 256);
    assert(pread(g_log_fd, first, 4, 0) == 4 && !memcmp(first, "xxxx", 4)); close(g_log_fd); g_log_fd = -1; unlink("log"); }
static char lines[65536]; static pthread_mutex_t lm = PTHREAD_MUTEX_INITIALIZER;
static int logged(const char *what) { int k = 0, f = open(AW_LOG, O_RDONLY); char *p; ssize_t n; assert(f >= 0); n = read(f, lines, sizeof lines - 1); close(f); lines[n > 0 ? n : 0] = 0;
    for (p = lines; (p = strstr(p, what)); ++p) ++k; return k; }
int main(void) {
    { FILE *f; assert(wifi_channel() == 36); f = fopen(AW_CHANNEL_TXT, "w"); fputs("149\r\n", f); fclose(f); assert(wifi_channel() == 149);
      f = fopen(AW_CHANNEL_TXT, "w"); fputs("6", f); fclose(f); assert(wifi_channel() == 36); f = fopen(AW_CHANNEL_TXT, "w"); fclose(f); assert(wifi_channel() == 36); unlink(AW_CHANNEL_TXT); }
    test_pings(); test_log(); fclose(fopen(AW_LOGS_ON, "w"));
    pthread_t t; struct sockaddr_in a = {.sin_family = AF_INET}; int c; unsigned gen; char b[8]; int64_t t0;
    on(0); assert(aawifi_main(0, 0) == 0 && !opens);
    on(1); open_ms = 600; pthread_create(&t, 0, prog, 0);
    until(AW_ST_STARTING); assert(opens == 1 && ask(AW_STATUS, 0, 0, 0, 0) == AW_ST_NONE);
    until(AW_ST_NONE);                                                      /* ready: waits for a phone */
    sleep_ms(50); assert(logged("ready: Wi-Fi ok, Bluetooth ok, network 'BMW AA' on channel 36") == 1);
    on_sta_authorized(0, 0); sleep_ms(2500); assert(logged("has not opened Android Auto") == 1);      /* (after 1 s here) once */
    on_sta_authorized(0, 0); on_sta_disconnected(0, 0, 3); sleep_ms(2200); assert(logged("has not opened Android Auto") == 1);
    on_sta_authorized(0, 0);                                                /* this one does open it */
    a.sin_port = tcp_port; a.sin_addr.s_addr = htonl(INADDR_LOOPBACK); c = socket(AF_INET, SOCK_STREAM, 0); assert(!connect(c, (void *)&a, sizeof a));
    until(AW_ST_READY); published(&gen); assert(gen == 1);
    assert(ask(AW_RECV, 8, 0, 1, 0) == -1 && ask(AW_CLAIM, 0, 0, 9, 0) == -1 && ask(AW_CLAIM, 0, 0, 1, 0) == 0); until(AW_ST_CLAIMED);
    sleep_ms(1100); assert(headset == BT_HEADSET_CALL);                     /* calls: after 10 s (here 2) they are the car's */
    for (int i = 0; i < 30 && headset != BT_HEADSET_GO; ++i) sleep_ms(100);
    assert(headset == BT_HEADSET_GO);
    assert(ask(AW_RECV, 8, 0, 1, 0) == 0 && ask(AW_RECV, 8, 50, 1, 0) == 0);  /* nothing yet */
    assert(send(c, "hello", 5, 0) == 5 && ask(AW_RECV, 8, 500, 1, 0) == 5 && !memcmp(rep, "hello", 5));
    assert(ask(AW_SEND, 3, 0, 1, "abc") == 3 && recv(c, b, 8, 0) == 3 && !memcmp(b, "abc", 3));
    close(c); assert(ask(AW_RECV, 8, 500, 1, 0) == -1); until(AW_ST_NONE);    /* the phone left */
    c = socket(AF_INET, SOCK_STREAM, 0); assert(!connect(c, (void *)&a, sizeof a)); until(AW_ST_READY);
    assert(ask(AW_CLAIM, 0, 0, 2, 0) == 0 && ask(AW_CLOSE, 0, 0, 2, 0) == 0 && recv(c, b, 8, 0) == 0); until(AW_ST_NONE); close(c);
    open_ms = 60000; plugged = 0; sleep_ms(6500); plugged = 1; assert(logged("has not opened Android Auto") == 1 && logged("waiting for the TP-Link dongle (USB works, no device on it)") == 1); until(AW_ST_STARTING);   /* plugged in again, slow this time */
    t0 = mono_ms(); on(0); pthread_join(t, 0); assert(cancelled == 1 && mono_ms() - t0 < 1500 && access(AW_IPC_FILE, F_OK) != 0);   /* switched off meanwhile */
    on(1); open_ms = 100; fail_open = 1; g_pubfd = -1; pthread_create(&t, 0, prog, 0); until(AW_ST_STARTING); until(AW_ST_NONE);    /* no luck: not "starting" while it pauses */
    t0 = mono_ms(); on(0); pthread_join(t, 0); assert(mono_ms() - t0 < 1500);
    return 0;
}
"""
with tempfile.TemporaryDirectory() as tmp:
    d = Path(tmp)
    (d / "sys").mkdir()
    (d / "sys/neutrino.h").write_text(neutrino)
    fix = lambda s: s.replace("/dev/shmem/", tmp + "/").replace("/mnt/hbdebug/aap", tmp).replace('"/dev/io-usb/io-usb"', '"/dev/null"')
    (d / "aw_ipc.h").write_text(fix((src / "aw_ipc.h").read_text()))
    (d / "aw_main.c").write_text(fix((src / "aw_main.c").read_text()).replace("#define AW_JOINED_MS 10000", "#define AW_JOINED_MS 1000").replace("#define AW_HEADSET_MS 10000", "#define AW_HEADSET_MS 2000"))
    (d / "main.c").write_text(code)
    subprocess.run(["gcc", "-std=gnu99", "-g", "-pthread", "-D_GNU_SOURCE", "-I", str(d), "-I", str(src), "-I", str(src / "common"),
                    str(d / "main.c"), str(src / "common/cp_log.c"), "-o", str(d / "t")], check=True)
    r = subprocess.run([str(d / "t")], cwd=d, timeout=60, capture_output=True, text=True)
    if r.returncode:
        print(r.stdout[-3000:], r.stderr[-3000:])
        raise SystemExit(1)
print("PASS aawifi: starting, ready, one connection claimed, read, written, closed, switched off while the stick starts; pings answered; the log starts over")
assert "#define WAIT_CLOCK CLOCK_MONOTONIC" in (src / "lwip_port/sys_arch.c").read_text()
print("PASS aawifi: lwIP's timers do not follow the CIC's clock when it is set")
