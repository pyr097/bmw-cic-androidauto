"""The Wi-Fi transport (aa_wifi.c) against a stand-in for aawifi's message side: claim, read, write, and what goes wrong."""
from pathlib import Path
import subprocess
import tempfile

lib = Path(__file__).resolve().parents[2] / "src/libcicaa"
neutrino = r"""
#include <stddef.h>
#include <stdint.h>
typedef struct { void *iov_base; size_t iov_len; } iov_t;
#define SETIOV(v, p, n) ((v)->iov_base = (void *)(p), (v)->iov_len = (n))
#define _NTO_SIDE_CHANNEL 0x40000000
int ConnectAttach(uint32_t, int, int, unsigned, int);
int ConnectDetach(int);
int MsgSendv(int, const iov_t *, int, const iov_t *, int);
"""
code = r"""
#include <assert.h>
#include <errno.h>
#include <stdarg.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>
#include <sys/neutrino.h>
#include "aa_wifi.h"
#include "aw_ipc.h"
static int attached, detached, attach_fails, claims, refuse, closes, gone, sends, last_timeout, sent; static unsigned gen;
static unsigned char wire[100000];
static void lg(const char *f, ...) { (void)f; }
static void publish(int pid, int state, unsigned g) {
    FILE *f = fopen(AW_IPC_FILE, "w"); gen = g; fprintf(f, "%10d %10d %d %10u\n", pid, 7, state, g); fclose(f);
}
int ConnectAttach(uint32_t nd, int pid, int chid, unsigned index, int flags) {
    assert(!nd && pid == getpid() && chid == 7 && index == _NTO_SIDE_CHANNEL && !flags);     /* the flag goes in index */
    if (attach_fails) { --attach_fails; errno = EINVAL; return -1; }
    ++attached; return 0x40000001;
}
int ConnectDetach(int c) { assert(c == 0x40000001); ++detached; return 0; }
int MsgSendv(int c, const iov_t *s, int sn, const iov_t *r, int rn) {
    const struct aw_req *q = s[0].iov_base;
    assert(c == 0x40000001 && s[0].iov_len == sizeof *q && !q->zero);
    if (gone) { errno = ESRCH; return -1; }
    switch (q->type) {
    case AW_CLAIM: ++claims; if (refuse) { --refuse; publish(getpid(), AW_ST_READY, gen + 1); return -1; } return q->gen == gen ? 0 : -1;
    case AW_RECV: last_timeout = q->b; assert(rn == 1 && (int)r[0].iov_len >= q->a && q->a <= AW_MAX_DATA);
        if (!q->b) return 0; memset(r[0].iov_base, 0x5a, q->a > 100 ? 100 : q->a); return q->a > 100 ? 100 : q->a;
    case AW_SEND: assert(sn == 2 && (int)s[1].iov_len == q->a && q->a <= AW_MAX_DATA); ++sends;
        memcpy(wire + sent, s[1].iov_base, q->a); sent += q->a; return q->a;
    case AW_CLOSE: ++closes; return 0;
    }
    assert(0); return -1;
}
int main(void) {
    static unsigned char b[100000]; aa_transport_t t; int i;
    for (i = 0; i < (int)sizeof b; ++i) b[i] = (unsigned char)(i * 7);
    unlink(AW_ON_FILE); unlink(AW_IPC_FILE);
    publish(getpid(), AW_ST_READY, 5); assert(!aa_wifi_on() && !aa_wifi_token());            /* switched off */
    fclose(fopen(AW_ON_FILE, "w")); assert(aa_wifi_token() == (AA_WIFI_TOKEN | 5));
    publish(getpid(), AW_ST_CLAIMED, 5); assert(!aa_wifi_token());
    publish(getpid(), AW_ST_NONE, 5); assert(!aa_wifi_token() && aa_wifi_open(lg, &t) == -1 && !attached);
    assert(!aa_wifi_starting()); publish(getpid(), AW_ST_STARTING, 5); assert(aa_wifi_starting() && !aa_wifi_token());
    publish(0x3ffffff, AW_ST_STARTING, 5); assert(!aa_wifi_starting());
    publish(0x3ffffff, AW_ST_READY, 5); assert(!aa_wifi_token());                            /* left by one that is gone */
    fclose(fopen(AW_IPC_FILE, "w")); assert(!aa_wifi_token());
    publish(getpid(), AW_ST_READY, 6); attach_fails = 1; refuse = 2;                          /* a new connection meanwhile */
    assert(aa_wifi_open(lg, &t) == 0 && claims == 3 && attached == 3 && detached == 2);
    assert(t.recv(0, b + 90000, 16384, 5) == 100 && last_timeout == 5 && b[90000] == 0x5a);
    assert(t.recv(0, b + 90000, 10, 0) == 0);
    assert(t.recv(0, b, 0, 5) == 0);
    for (i = 0; i < 90000; ++i) b[i] = (unsigned char)(i * 7);
    assert(t.send(0, b, 70000) == 70000 && sends == 3 && !memcmp(b, wire, 70000));           /* in pieces */
    aa_wifi_close(); assert(closes == 1 && detached == 3); aa_wifi_close(); assert(closes == 1);
    assert(t.recv(0, b, 10, 5) == -1 && t.send(0, b, 10) == -1);
    publish(getpid(), AW_ST_READY, 9); assert(aa_wifi_open(lg, &t) == 0); gone = 1;          /* aawifi died */
    assert(t.recv(0, b, 10, 5) == -1 && t.send(0, b, 10) == -1); aa_wifi_close(); assert(detached == 4);
    return 0;
}
"""
with tempfile.TemporaryDirectory() as tmp:
    d = Path(tmp)
    (d / "sys").mkdir()
    (d / "sys/neutrino.h").write_text(neutrino)
    h = (lib / "aw_ipc.h").read_text()
    assert '"/dev/shmem/aawifi.chan"' in h and '"/mnt/hbdebug/aap/aawifi.on"' in h
    (d / "aw_ipc.h").write_text(h.replace("/dev/shmem/", tmp + "/").replace("/mnt/hbdebug/aap/", tmp + "/"))
    for n in ("aa_wifi.c", "aa_wifi.h", "aa_core.h"):
        (d / n).write_text((lib / n).read_text())
    (d / "main.c").write_text(code)
    subprocess.run(["gcc", "-std=gnu99", "-Wall", "-I", str(d), str(d / "main.c"), str(d / "aa_wifi.c"), "-o", str(d / "t")], check=True)
    subprocess.run([str(d / "t")], check=True, timeout=30)
print("PASS Wi-Fi transport: switch, stale file, claim retries, reads, split writes, aawifi gone")
