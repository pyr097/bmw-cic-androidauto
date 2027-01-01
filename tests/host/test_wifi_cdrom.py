"""aawifi's USB driver against a fake io-usb: a Wi-Fi stick that starts as a CD-ROM (0bda:1a2b), taken or not by the CIC's
own driver first. Times are 20 times shorter than in the car."""
from pathlib import Path
import re
import subprocess
import tempfile

src = Path(__file__).resolve().parents[2] / "third_party/aawifi/src"
usbdi = r"""
#include <stddef.h>
#include <stdint.h>
#include <time.h>
#define EOK 0
typedef uint8_t _uint8; typedef uint16_t _uint16; typedef uint32_t _uint32;
#define USB_VERSION 1
#define USBD_VERSION 1
#define USBD_CONNECT_WILDCARD 0xffffffffu
#define USBD_TIME_INFINITY 0xffffffffu
#define USBD_URB_STATUS_MASK 0xff000000u
#define USBD_STATUS_CMP 0x01000000u
#define URB_DIR_IN 1
#define URB_DIR_OUT 2
#define URB_SHORT_XFER_OK 4
#define USB_DESC_ENDPOINT 5
#define USB_ENDPOINT_IN 0x80
#define USB_ATTRIB_BULK 2
#define USB_ATTRIB_INTERRUPT 3
#define _USBDI_NFUNCS 3
struct usbd_connection { int x; }; struct usbd_device { int kind; }; struct usbd_pipe { int in, kind; }; struct usbd_desc_node { int kind; };
struct usbd_urb { uint8_t *buf; unsigned len, got; };
typedef struct { _uint32 vendor, device, dclass, subclass, protocol; } usbd_device_ident_t;
typedef struct { _uint8 path, devno; _uint16 generation; usbd_device_ident_t ident; _uint32 config, iface, alternate; } usbd_device_instance_t;
typedef struct { _uint32 n; void (*insertion)(struct usbd_connection *, usbd_device_instance_t *);
    void (*removal)(struct usbd_connection *, usbd_device_instance_t *); void (*event)(void); } usbd_funcs_t;
typedef struct { int vusb, vusbd; usbd_device_ident_t *ident; usbd_funcs_t *funcs; int connect_wait; } usbd_connect_parm_t;
typedef union { struct { _uint8 bEndpointAddress, bmAttributes; _uint16 wMaxPacketSize; } endpoint; } usbd_descriptors_t;
typedef usbd_descriptors_t usbd_device_descriptor_t;
int usbd_connect(usbd_connect_parm_t *, struct usbd_connection **); int usbd_disconnect(struct usbd_connection *);
int usbd_attach(struct usbd_connection *, usbd_device_instance_t *, size_t, struct usbd_device **); int usbd_detach(struct usbd_device *);
usbd_device_descriptor_t *usbd_device_descriptor(struct usbd_device *, struct usbd_desc_node **);
void *usbd_interface_descriptor(struct usbd_device *, _uint8, _uint8, _uint8, struct usbd_desc_node **);
usbd_descriptors_t *usbd_parse_descriptors(struct usbd_device *, struct usbd_desc_node *, _uint8, int, struct usbd_desc_node **);
int usbd_open_pipe(struct usbd_device *, usbd_descriptors_t *, struct usbd_pipe **); int usbd_close_pipe(struct usbd_pipe *); int usbd_abort_pipe(struct usbd_pipe *);
struct usbd_urb *usbd_alloc_urb(struct usbd_urb *); struct usbd_urb *usbd_free_urb(struct usbd_urb *); void *usbd_alloc(size_t); void usbd_free(void *);
int usbd_setup_vendor(struct usbd_urb *, _uint32, _uint16, _uint16, _uint16, _uint16, void *, _uint32);
int usbd_setup_bulk(struct usbd_urb *, _uint32, void *, _uint32); int usbd_setup_interrupt(struct usbd_urb *, _uint32, void *, _uint32);
int usbd_io(struct usbd_urb *, struct usbd_pipe *, void (*)(struct usbd_urb *, struct usbd_pipe *, void *), void *, _uint32);
int usbd_urb_status(struct usbd_urb *, _uint32 *, _uint32 *);
"""
code = r"""
#define _GNU_SOURCE
#define __QNX__ 1
#define CP_USBDI_H "fake_usbdi.h"
#include "driver.c"
#include <assert.h>
#include <stdarg.h>
enum { CD = 1, WLAN, BT, OTHER, NOTHING };
static struct usbd_connection conn; static usbd_funcs_t *cb; static pthread_mutex_t bus = PTHREAD_MUTEX_INITIALIZER;
static int mode;                 /* what is plugged in: CD, or WLAN (the composite device) */
static int busy, umass_at, ejects, umass_ejects, deaf, off, gen; static int64_t t0;
static usbd_device_instance_t inst(int kind) {
    usbd_device_instance_t i; memset(&i, 0, sizeof i); i.path = 1; i.devno = 1; i.generation = gen; i.config = 1;
    i.ident.vendor = kind == CD ? 0x0bda : 0x2357; i.ident.device = kind == CD ? 0x1a2b : 0x013c;
    if (kind == CD) { i.ident.dclass = 8; } else if (kind == WLAN) { i.ident.dclass = i.ident.subclass = i.ident.protocol = 0xff; i.iface = 2; }
    else { i.ident.dclass = 0xe0; i.ident.subclass = i.ident.protocol = 1; }
    return i;
}
static void tell(int on) {
    int k; if (mode == NOTHING) return;
    if (mode == OTHER) { for (k = 0; k < 3; ++k) { usbd_device_instance_t i; memset(&i, 0, sizeof i); i.path = 1; i.devno = 2 + k / 2; i.iface = k % 2;
        i.ident.vendor = k < 2 ? 0x0424 : 0x058f; i.ident.device = k < 2 ? 0x2512 : 0x6387; if (on && cb) cb->insertion(&conn, &i); } return; }
    for (k = mode == CD ? CD : WLAN; k <= (mode == CD ? CD : BT); ++k) { usbd_device_instance_t i = inst(k); if (cb) (on ? cb->insertion : cb->removal)(&conn, &i); }
}
static void *switch_main(void *a) { (void)a; sleep_ms(40); tell(0); pthread_mutex_lock(&bus); mode = WLAN; ++gen; pthread_mutex_unlock(&bus); sleep_ms(20); tell(1); return 0; }
static void ejected(void) { pthread_t t; if (deaf) { --deaf; return; } pthread_create(&t, 0, switch_main, 0); pthread_detach(t); }
static int refuse; int usbd_connect(usbd_connect_parm_t *p, struct usbd_connection **c) { if (refuse) return EBUSY; cb = p->funcs; *c = &conn; tell(1); return 0; }
int usbd_disconnect(struct usbd_connection *c) { (void)c; cb = 0; return 0; }
int usbd_attach(struct usbd_connection *c, usbd_device_instance_t *i, size_t n, struct usbd_device **d) {
    (void)c; (void)n; if (i->ident.device == 0x1a2b && busy) { if (busy > 0) --busy; return EBUSY; }
    *d = calloc(1, sizeof **d); (*d)->kind = i->ident.device == 0x1a2b ? CD : i->iface == 2 ? WLAN : BT; return 0; }
int usbd_detach(struct usbd_device *d) { free(d); return 0; }
static usbd_descriptors_t desc[8];
usbd_device_descriptor_t *usbd_device_descriptor(struct usbd_device *d, struct usbd_desc_node **n) { (void)d; (void)n; return &desc[7]; }
void *usbd_interface_descriptor(struct usbd_device *d, _uint8 a, _uint8 b, _uint8 c, struct usbd_desc_node **n) { (void)d; (void)a; (void)b; (void)c; (void)n; return desc; }
usbd_descriptors_t *usbd_parse_descriptors(struct usbd_device *d, struct usbd_desc_node *n, _uint8 t, int i, struct usbd_desc_node **e) {
    (void)d; (void)n; (void)t; (void)e; if (i > 2) return 0; desc[i].endpoint.wMaxPacketSize = 512;
    desc[i].endpoint.bEndpointAddress = i == 1 ? 2 : 0x81 + i; desc[i].endpoint.bmAttributes = i == 2 ? 3 : 2; return &desc[i]; }
int usbd_open_pipe(struct usbd_device *d, usbd_descriptors_t *e, struct usbd_pipe **p) { *p = calloc(1, sizeof **p); (*p)->kind = d->kind; (*p)->in = e->endpoint.bEndpointAddress >> 7; return 0; }
int usbd_close_pipe(struct usbd_pipe *p) { free(p); return 0; } int usbd_abort_pipe(struct usbd_pipe *p) { (void)p; return 0; }
struct usbd_urb *usbd_alloc_urb(struct usbd_urb *u) { (void)u; return calloc(1, sizeof *u); } struct usbd_urb *usbd_free_urb(struct usbd_urb *u) { free(u); return 0; }
void *usbd_alloc(size_t n) { return calloc(1, n); } void usbd_free(void *p) { free(p); }
int usbd_setup_vendor(struct usbd_urb *u, _uint32 f, _uint16 r, _uint16 t, _uint16 v, _uint16 i, void *b, _uint32 n) { (void)f; (void)r; (void)t; (void)v; (void)i; u->buf = b; u->len = n; return 0; }
int usbd_setup_bulk(struct usbd_urb *u, _uint32 f, void *b, _uint32 n) { (void)f; u->buf = b; u->len = n; return 0; }
int usbd_setup_interrupt(struct usbd_urb *u, _uint32 f, void *b, _uint32 n) { return usbd_setup_bulk(u, f, b, n); }
int usbd_io(struct usbd_urb *u, struct usbd_pipe *p, void (*f)(struct usbd_urb *, struct usbd_pipe *, void *), void *h, _uint32 ms) {
    (void)ms; u->got = u->len;
    if (p->kind == CD && p->in) { memset(u->buf, 0, 13); memcpy(u->buf, "USBS", 4); u->got = 13; }
    else if (p->kind == CD && u->buf[15] == 0x1b) { assert(u->len == 31 && u->buf[19] == 2); ++ejects; ejected(); }
    if (f) f(u, p, h); return 0; }
int usbd_urb_status(struct usbd_urb *u, _uint32 *s, _uint32 *n) { *s = USBD_STATUS_CMP; *n = u->got; return 0; }
/* the CIC's devb-umass: its CD-ROM device comes only after about a minute */
static int cd_devs(char (*n)[CD_NAME_MAX], int max) {
    assert(max > 1); strcpy(n[0], "/dev/umass/usbcd_other"); if (!umass_at || now_ms() - t0 < umass_at || mode != CD) return 1;
    strcpy(n[1], "/dev/umass/usbcd1"); return 2; }
static int cd_dev_ident(const char *p, char *id, size_t n) { (void)n; strcpy(id, strstr(p, "other") ? "1234-5678-DISC" : "0BDA-1A2B-1"); return 0; }
static int cd_dev_scsi(const char *p, const uint8_t c[6], unsigned *cam, int *key) {
    assert(!strstr(p, "other")); *cam = 1; *key = -1; if (c[0] == 0x1b) { ++umass_ejects; ejected(); } return 0; }
static int cancelled(void) { return off && now_ms() - t0 > off; }
int cp_log_threshold; void cp_log(int l, const char *t, const char *f, ...) { va_list a; (void)l; (void)t; va_start(a, f); vprintf(f, a); va_end(a); puts(""); }
/* as aw_main.c does it: look for a dongle, then open it with 15 s; returns the ms it took, -1 not opened */
static int run(int what, int held, int umass, int no_ear, int off_at) {
    struct rtl_usb *w = 0; struct bt_hci_usb *b = 0; struct cp_rtl_qnx *r; int ms;
    mode = what; busy = held; umass_at = umass; deaf = no_ear; off = off_at; ejects = umass_ejects = 0; ++gen; t0 = now_ms();
    assert(cp_rtl_qnx_probe(400)); r = cp_rtl_qnx_open(now_ms() + 750, cancelled, &w, &b); ms = (int)(now_ms() - t0);
    printf("-> %s after %d ms, %d + %d ejects\n", r ? "open" : "not open", ms, ejects, umass_ejects);
    if (r) { assert(w && b); cp_rtl_qnx_close(r); } sleep_ms(150); return r ? ms : -1 - ms;
}
int main(void) {
    /* no dongle: the log can say what is there instead */
    mode = OTHER; assert(!cp_rtl_qnx_probe(60) && !strcmp(cp_rtl_qnx_seen(), "USB works, other devices: 0424:2512 058f:6387"));
    mode = NOTHING; assert(!cp_rtl_qnx_probe(60) && !strcmp(cp_rtl_qnx_seen(), "USB works, no device on it"));
    refuse = 1; assert(!cp_rtl_qnx_probe(60) && !strcmp(cp_rtl_qnx_seen(), "the CIC's USB does not answer yet")); refuse = 0;
    assert(run(WLAN, 0, 0, 0, 0) >= 0 && !ejects && !umass_ejects);                 /* a T2UB Nano that is Wi-Fi at once */
    assert(run(CD, 0, 0, 0, 0) >= 0 && ejects == 1);                                /* a CD-ROM nobody holds */
    assert(run(CD, 4, 0, 0, 0) >= 0 && ejects == 1);                                /* looked at by the CIC for a moment */
    int ms = run(CD, -1, 3000, 0, 0); assert(ms >= 3000 && ms < 4500 && !ejects && umass_ejects == 1);  /* held for a minute: beyond the 15 s */
    assert(run(CD, 0, 0, 1, 0) >= 0 && ejects == 2);                                /* says "passed", stays a CD-ROM: again */
    ms = run(CD, -1, 0, 0, 300); assert(ms < 0 && ms > -900);                       /* Wireless switched off meanwhile */
    ms = run(CD, -1, 0, 0, 0); assert(ms < -5900 && ms > -8000);                    /* never let go: 2 minutes, not for ever */
    return 0;
}
"""
with tempfile.TemporaryDirectory() as tmp:
    d = Path(tmp)
    s = (src / "cic/usb_rtl8821cu_qnx.c").read_text()
    for name in ("CD_ATTACH_MS", "CD_LOOK_MS", "CD_UMASS_MS", "CD_AGAIN_MS", "CD_OPEN_MAX_MS", "CD_AFTER_MS"):
        s, n = re.subn(rf"(#define {name}) (\d+)", lambda m: f"{m[1]} {int(m[2]) // 20}", s)
        assert n == 1, name
    (d / "driver.c").write_text(s)
    (d / "fake_usbdi.h").write_text(usbdi)
    (d / "main.c").write_text(code)
    subprocess.run(["gcc", "-std=gnu99", "-g", "-pthread", "-I", str(d), "-I", str(src), "-I", str(src / "cic"), "-I", str(src / "common"),
                    str(d / "main.c"), "-o", str(d / "t")], check=True)
    r = subprocess.run([str(d / "t")], timeout=60, capture_output=True, text=True)
    if r.returncode:
        print(r.stdout[-6000:], r.stderr[-2000:])
        raise SystemExit(1)
print("PASS Wi-Fi stick as CD-ROM: free, busy, held for a minute, second eject, switched off, given up")
