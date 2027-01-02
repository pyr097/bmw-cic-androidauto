"""aawifi's Bluetooth stack with a stand-in for the controller: a call's sound is refused and leaves the phone's link alone,
and the stack is not freed under a thread that still uses a channel (switched off, or dongle pulled)."""
from pathlib import Path
import subprocess
import tempfile

src = Path(__file__).resolve().parents[2] / "third_party/aawifi/src"
code = r"""
#include "bt/bt_rfcomm.c"
#undef TAG
#define put_be16 sdp_put_be16
#include "bt/bt_stack.c"
#include <assert.h>
int bt_rtl_download_fw(struct bt_hci_usb *u, const char *d);
/* ---- the controller: every command succeeds, events are queued, the commands are kept ---- */
static pthread_mutex_t m = PTHREAD_MUTEX_INITIALIZER; static uint8_t ev[64][64]; static int ev_n[64], ev_w, ev_r, gone;
static uint8_t cmd[256][16]; static int cmd_n;
static void event(const uint8_t *e, int n) { pthread_mutex_lock(&m); memcpy(ev[ev_w % 64], e, n); ev_n[ev_w++ % 64] = n; pthread_mutex_unlock(&m); }
static int send_cmd(struct bt_hci_usb *u, const uint8_t *c, size_t n) { uint8_t r[24] = {0x0e, 13, 1, c[0], c[1], 0}; (void)u;
    pthread_mutex_lock(&m); memcpy(cmd[cmd_n++ % 256], c, n > 16 ? 16 : n); pthread_mutex_unlock(&m); if (gone) return -1;
    if (c[0] == 0x05 && c[1] == 0x10) { r[6] = 0xfd; r[7] = 3; } event(r, 15); return 0; }
static int recv_evt(struct bt_hci_usb *u, uint8_t *b, size_t cap, int ms) { int n = 0; (void)u; (void)cap; (void)ms; if (gone) return -1;
    pthread_mutex_lock(&m); if (ev_r < ev_w) { n = ev_n[ev_r % 64]; memcpy(b, ev[ev_r++ % 64], n); } pthread_mutex_unlock(&m); if (!n) usleep(2000); return n; }
static int send_acl(struct bt_hci_usb *u, const uint8_t *a, size_t n) { (void)u; (void)a; (void)n; return gone ? -1 : 0; }
static int recv_acl(struct bt_hci_usb *u, uint8_t *b, size_t cap, int ms) { (void)u; (void)b; (void)cap; (void)ms; usleep(5000); return gone ? -1 : 0; }
static int sent(unsigned op) { int i, k = 0; pthread_mutex_lock(&m); for (i = 0; i < cmd_n && i < 256; ++i) if ((cmd[i][0] | cmd[i][1] << 8) == (int)op) ++k; pthread_mutex_unlock(&m); return k; }
/* ---- a user of a channel, as aw_main.c's: it is slow to go after the channel has ended ---- */
static int users, late; static pthread_mutex_t um = PTHREAD_MUTEX_INITIALIZER;
static void *user_main(void *a) { struct cp_stream *s = a; uint8_t b[8]; while (s->read(s, b, 8, 1000) >= 0) ; usleep(late); (void)s->write(s, b, 4); s->close(s);
    pthread_mutex_lock(&um); --users; pthread_mutex_unlock(&um); return NULL; }
static int waited; static int ended(void *u) { int n = 1; (void)u; ++waited; while (n) { usleep(1000); pthread_mutex_lock(&um); n = users; pthread_mutex_unlock(&um); } return 1; }
static int never(void *u) { (void)u; ++waited; return 0; }
static void run(int pull, int stuck) {
    static struct bt_hci_usb usb; struct bt_stack_cfg cfg; struct bt_stack *bt; pthread_t t; struct dlc *d; int i;
    static const uint8_t ask[] = {0x04, 10, 6, 5, 4, 3, 2, 1, 0, 0, 0, 1}, up[] = {0x03, 11, 0, 7, 0, 6, 5, 4, 3, 2, 1, 1, 0};
    usb.send_cmd = send_cmd; usb.recv_evt = recv_evt; usb.send_acl = send_acl; usb.recv_acl = recv_acl; gone = ev_w = ev_r = cmd_n = waited = 0;
    memset(&cfg, 0, sizeof cfg); cfg.local_name = "BMW AA"; cfg.on_streams_ended = stuck ? never : ended;
    bt = bt_stack_start(&usb, &cfg); assert(bt);
    event(ask, sizeof ask); event(up, sizeof up); for (i = 0; i < 1000 && !bt->connected; ++i) usleep(2000);
    assert(bt->connected && bt->acl_handle == 7 && sent(0x0409) == 1);
    /* the sound of a call, both kinds: refused; its end, also reported as a "connection", does not touch the phone's link */
    for (i = 0; i <= 2; i += 2) { uint8_t c[12], e[13]; memcpy(c, ask, 12); c[11] = i; event(c, 12); memcpy(e, up, 13); e[2] = i ? 0x0d : 0; e[3] = 9; e[11] = 0; event(e, 13); }
    usleep(60000); assert(sent(0x042a) == 2 && sent(0x0409) == 1 && sent(0x040a) == 0 && bt->connected && bt->acl_handle == 7 && bt->l2cap);
    /* one channel in use, by a thread waiting for the phone */
    pthread_mutex_lock(&bt->link_lock);
    { struct bt_rfcomm_ops o; memset(&o, 0, sizeof o); o.tx = rfcomm_l2cap_tx; o.user = bt; bt->rfcomm = bt_rfcomm_create(0, &o); }
    d = dlc_new(bt->rfcomm, 2, 0); assert(d); d->up = 1; d->ready_notified = 1; bt->rfcomm_handed_out = 1; pthread_mutex_unlock(&bt->link_lock);
    if (!stuck) { users = 1; assert(!pthread_create(&t, 0, user_main, &d->stream)); }
    usleep(20000); if (pull) gone = 1;
    bt_stack_stop(bt); assert(waited == 1);
    if (!stuck) { assert(!users); pthread_join(t, 0); } }
/* ---- the Headset connection: up before the session, gone while it runs, asked for again after it ---- */
static int acl_disc, acl_sdp;
static int count_acl(struct bt_hci_usb *u, const uint8_t *a, size_t n) { (void)u; /* ACL 4, L2CAP 4, RFCOMM: address, control */
    if (n > 9 && a[9] == RF_DISC && a[8] >> 2 == 4) ++acl_disc; if (n > 10 && a[6] == 1 && a[8] == 2 && a[12] == 1) ++acl_sdp; return 0; }
static void headset(void) {
    static struct bt_hci_usb usb; struct bt_stack_cfg cfg; struct bt_stack *bt; struct dlc *d; int i;
    static const uint8_t ask[] = {0x04, 10, 6, 5, 4, 3, 2, 1, 0, 0, 0, 1}, up[] = {0x03, 11, 0, 7, 0, 6, 5, 4, 3, 2, 1, 1, 0}, call[] = {0x04, 10, 6, 5, 4, 3, 2, 1, 0, 0, 0, 2};
    usb.send_cmd = send_cmd; usb.recv_evt = recv_evt; usb.send_acl = count_acl; usb.recv_acl = recv_acl; gone = ev_w = ev_r = cmd_n = users = 0;
    memset(&cfg, 0, sizeof cfg); cfg.local_name = "BMW AA"; cfg.on_streams_ended = ended; bt = bt_stack_start(&usb, &cfg); assert(bt);
    event(ask, sizeof ask); event(up, sizeof up); for (i = 0; i < 1000 && !bt->connected; ++i) usleep(2000);
    pthread_mutex_lock(&bt->link_lock); bt->iap2_open_at = 0; bt->rfcomm_cid = 0x41;
    { struct bt_rfcomm_ops o; memset(&o, 0, sizeof o); o.tx = rfcomm_l2cap_tx; o.on_ready = on_rfcomm_ready; o.on_closed = on_rfcomm_closed; o.user = bt; bt->rfcomm = bt_rfcomm_create(1, &o); }
    d = dlc_new(bt->rfcomm, 4, 1); d->up = 1; d->ready_notified = 1; on_rfcomm_ready(bt, &d->stream, 2, 1); bt->served = 1; assert(bt->hsp_up);
    pthread_mutex_unlock(&bt->link_lock);
    bt_stack_headset(bt, BT_HEADSET_KEEP); assert(bt->hsp_up && !d->closed);
    bt_stack_headset(bt, BT_HEADSET_CALL); assert(bt->hsp_up && !d->closed);                 /* a session has just begun */
    event(call, 12); usleep(50000); assert(!bt->hsp_up && d->closed && d->released && sent(0x042a) == 1);  /* a call: at once */
    bt_stack_headset(bt, BT_HEADSET_CALL); assert(bt->hsp_want == BT_HEADSET_GO); bt_stack_headset(bt, BT_HEADSET_GO);
    usleep(50000); assert(!bt->iap2_open_at && bt->connected);                                /* the link stays, nothing is opened */
    bt->page_at = 1; usleep(30000); assert(bt->page_at == 1); bt->page_at = 0;
    bt_stack_headset(bt, BT_HEADSET_KEEP); assert(bt->iap2_open_at && bt->hsp_again);         /* session over: the phone's Headset again */
    usleep(1100000); assert(bt->iap2_open_tries == 1 && bt->iap2_open_at);
    bt_stack_headset(bt, BT_HEADSET_KEEP); assert(bt->iap2_open_tries == 1);
    pthread_mutex_lock(&bt->link_lock); d = dlc_new(bt->rfcomm, 4, 1); d->up = d->ready_notified = 1; on_rfcomm_ready(bt, &d->stream, 2, 1); pthread_mutex_unlock(&bt->link_lock);
    assert(bt->hsp_up && !bt->hsp_again && !bt->iap2_open_at);
    bt_stack_headset(bt, BT_HEADSET_GO); assert(!bt->hsp_up && d->closed);                    /* the next session, without a call */
    bt_stack_stop(bt); }
int main(void) { headset(); for (late = 0; late <= 100000; late += 50000) { run(0, 0); run(1, 0); } run(0, 1); return 0; }
"""
with tempfile.TemporaryDirectory() as tmp:
    d = Path(tmp)
    (d / "t.c").write_text(code)
    subprocess.run(["gcc", "-std=gnu99", "-g", "-w", "-pthread", "-D_GNU_SOURCE", "-fsanitize=address", "-I", str(src), "-I", str(src / "common"), "-I", str(src / "bt"),
                    str(d / "t.c"), str(src / "bt/bt_l2cap.c"), str(src / "bt/bt_sdp.c"), str(src / "bt/bt_rtl_fw.c"), str(src / "common/cp_log.c"), "-o", str(d / "t")], check=True)
    r = subprocess.run([str(d / "t")], cwd=d, timeout=120, capture_output=True, text=True, env={"ASAN_OPTIONS": "detect_leaks=0"})
    if r.returncode:
        print(r.stdout[-3000:], r.stderr[-6000:])
        raise SystemExit(1)
print("PASS aawifi: a call's sound is refused, the phone's Bluetooth link stays; the Headset connection goes while a session runs; the stack waits for the users of its channels")
