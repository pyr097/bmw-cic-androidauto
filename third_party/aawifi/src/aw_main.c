/*
 * aawifi - wireless Android Auto for the BMW CIC with a TP-Link Archer T2UB Nano (Realtek RTL8821CU).
 *
 * Copyright (C) 2026. GPL-3.0-or-later (see LICENSE): it is built on bmw-cic-mmi's Bluetooth, Wi-Fi and network code
 * (https://github.com/wdijahah/bmw-cic-mmi, tag 2026.12.19-pr2, GPL-3.0; its USB driver as of commit 39e26192). The Android Auto wireless handshake follows
 * WirelessAndroidAutoDongle (https://github.com/nisargjhaveri/WirelessAndroidAutoDongle, MIT).
 *
 * Its own process, started by AAPlugin when AW_ON_FILE exists:
 *   - the dongle: 5 GHz WPA2 access point "BMW AA" (192.168.50.1, DHCP) and Bluetooth "BMW AA";
 *   - Bluetooth: we connect a known phone's Headset AG, the phone opens Android Auto's channel to us; there it gets
 *     our address and port (WifiStartRequest) and the access point (WifiInfoResponse);
 *   - TCP port AW_TCP_PORT: the phone's Android Auto connection, which libcicaa (in HmiMain) reads and writes through
 *     QNX messages (aw_ipc.h). Android Auto's protocol over it is the one of the USB cable.
 */
#include <errno.h>
#include <fcntl.h>
#include <pthread.h>
#include <signal.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/neutrino.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>

#include "aw_ipc.h"
#include "aw_sock.h"
#include "bt/bt_stack.h"
#include "cic/usb_rtl8821cu_qnx.h"
#include "cp_log.h"
#include "net/cp_net.h"
#include "wireless/cp_wireless.h"

#define TAG "aawifi"
#define AW_VERSION "aawifi 0.8 (BMW AA)"
#define AW_NAME "BMW AA"                     /* Bluetooth name and Wi-Fi SSID */
#define AW_DIR "/mnt/hbdebug/aap"
#define AW_STATE_DIR AW_DIR "/aawifi.d"      /* paired phones, Wi-Fi password, EFUSE copy (aawifi itself is the program) */
#define AW_CHANNEL_TXT AW_DIR "/wifichannel.txt" /* the 5 GHz channel, 36 or 149; no file: 36 (installer, from the stick) */
#define AW_LOGS_ON AW_DIR "/logs.on"         /* the AA plugin's "Logging" switch */
#define AW_LOG AW_DIR "/logs/aawifi.log"
#define AW_LOG_MAX (1024 * 1024)
#define AW_FW_DIR_CPL "/mnt/hbdebug/cpl/fw"  /* CarPlay's installer puts the dongle firmware here */
#define AW_FW_DIR_AAP AW_DIR "/fw"           /* or ours */
#define AW_IO_USB "/dev/io-usb/io-usb"
#define AW_AP_IP "192.168.50.1"
#define AW_STALE_MS 15000                    /* a claimed connection nobody reads this long: its client is gone */
#define AW_JOINED_MS 10000                   /* on the Wi-Fi this long without opening Android Auto: logged */
#define AW_HEADSET_MS 10000                  /* a session runs this long: the Headset connection goes, calls are the car's */
#define AW_PAGE_MS 20000                     /* a known phone is called this often while none is here */

/* The channel of the access point, read each time it starts. Only these two: the 40 MHz channel is made with the one
 * above. Some phones do not see 36 (found and solved by frvnzz for CarPlay, bmw-cic-mmi 621438a). */
static uint8_t wifi_channel(void)
{
    FILE *f = fopen(AW_CHANNEL_TXT, "r");
    int v = 36;
    if (!f)
        return 36;
    if (fscanf(f, "%d", &v) != 1 || (v != 36 && v != 149)) {
        LOGW(TAG, "wifichannel.txt ignored: 36 or 149 expected");
        v = 36;
    }
    fclose(f);
    return (uint8_t)v;
}

/* ---- log ---- */

static int g_log_fd = -1;
static pthread_mutex_t g_log_lock = PTHREAD_MUTEX_INITIALIZER;

static void log_sink(const char *line)
{
    struct stat st;
    if (g_log_fd < 0)
        return;
    if (fstat(g_log_fd, &st) == 0 && st.st_size > AW_LOG_MAX) {
        (void)ftruncate(g_log_fd, 0);
        (void)lseek(g_log_fd, 0, SEEK_SET); /* else the next line is written 1 MB on, and every one after starts over */
    }
    (void)write(g_log_fd, line, strlen(line));
    (void)write(g_log_fd, "\n", 1);
}

static void log_open(void)
{
    pthread_mutex_lock(&g_log_lock);
    if (access(AW_LOGS_ON, F_OK) == 0) {
        mkdir(AW_DIR "/logs", 0755);
        g_log_fd = open(AW_LOG, O_WRONLY | O_CREAT | O_TRUNC, 0644);
        cp_log_threshold = CP_LOG_INFO;
    } else {
        cp_log_threshold = CP_LOG_OFF;
    }
    cp_log_sink = log_sink;
    pthread_mutex_unlock(&g_log_lock);
}

static int64_t mono_ms(void)
{
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (int64_t)ts.tv_sec * 1000 + ts.tv_nsec / 1000000;
}

static void sleep_ms(int ms)
{
    struct timespec ts;
    ts.tv_sec = ms / 1000;
    ts.tv_nsec = (long)(ms % 1000) * 1000000L;
    nanosleep(&ts, NULL);
}

/* ---- the phone's TCP connection ---- */

static pthread_mutex_t g_lock = PTHREAD_MUTEX_INITIALIZER;
static int g_fd = -1;           /* the phone's Android Auto connection */
static int g_state = AW_ST_NONE;
static unsigned g_gen;          /* counts connections */
static int64_t g_last_io;       /* last request of the client that claimed it */
static struct cp_wireless *g_w; /* the running access point, or NULL */
static int g_starting;          /* a dongle is there, its Wi-Fi is not up yet (it can still be a CD-ROM): published */
static int64_t g_claimed_at;
static int64_t g_joined_at;     /* a phone joined the Wi-Fi then and did not open Android Auto yet; 0: none, or logged */
static int g_chid = -1;         /* our channel for libcicaa's requests */
static int g_pubfd = -1;        /* AW_IPC_FILE, kept open: rewritten in place at each change of state */

/* With g_lock held. libcicaa's HMI-thread poll reads this file instead of sending us a message, so a stuck aawifi can
 * never hold up HmiMain's HMI thread. Fixed width, one write: the whole line is replaced each time. */
static void state_publish(void)
{
    char b[48];
    int n;
    if (g_pubfd < 0)
        return;
    n = snprintf(b, sizeof(b), "%10d %10d %d %10u\n", (int)getpid(), g_chid,
                 g_state == AW_ST_NONE && g_starting ? AW_ST_STARTING : g_state, g_gen);
    if (lseek(g_pubfd, 0, SEEK_SET) == 0)
        (void)write(g_pubfd, b, (size_t)n);
}

static void starting_set(int on)
{
    pthread_mutex_lock(&g_lock);
    if (g_starting != on) {
        g_starting = on;
        state_publish();
    }
    pthread_mutex_unlock(&g_lock);
}

static void conn_drop(unsigned gen, const char *why)
{
    int fd = -1;
    pthread_mutex_lock(&g_lock);
    if (g_gen == gen && g_fd >= 0) {
        fd = g_fd;
        g_fd = -1;
        g_state = AW_ST_NONE;
        state_publish();
    }
    pthread_mutex_unlock(&g_lock);
    if (fd >= 0) {
        LOGI(TAG, "phone connection %u closed: %s", gen, why);
        aw_sock_close(fd);
    }
}

static void *accept_main(void *arg)
{
    int lfd = (int)(long)arg;
    for (;;) {
        int c = aw_sock_accept(lfd), old = -1;
        unsigned gen;
        if (c < 0) {
            sleep_ms(500);
            continue;
        }
        pthread_mutex_lock(&g_lock);
        old = g_fd;
        g_fd = c;
        gen = ++g_gen;
        g_state = AW_ST_READY;
        g_last_io = mono_ms();
        g_joined_at = 0;
        state_publish();
        pthread_mutex_unlock(&g_lock);
        if (old >= 0)
            aw_sock_close(old); /* a session on the old one ends: its next read fails */
        LOGI(TAG, "phone connected to Android Auto's port (connection %u)", gen);
    }
    return NULL;
}

static int listen_start(void)
{
    static int started;
    pthread_t t;
    int fd;
    if (started)
        return 0;
    if (cp_net_init() != 0)
        return -1;
    fd = aw_sock_listen(AW_TCP_PORT);
    if (fd < 0 || pthread_create(&t, NULL, accept_main, (void *)(long)fd) != 0) {
        LOGE(TAG, "TCP port %d: cannot listen", AW_TCP_PORT);
        if (fd >= 0)
            aw_sock_close(fd);
        return -1;
    }
    pthread_detach(t);
    started = 1;
    LOGI(TAG, "listening on TCP port %d", AW_TCP_PORT);
    return 0;
}

/* ---- requests from libcicaa (aw_ipc.h) ---- */


static void *ipc_main(void *arg)
{
    uint8_t *msg = malloc(sizeof(struct aw_req) + AW_MAX_DATA);
    (void)arg;
    if (!msg)
        return NULL;
    for (;;) {
        struct aw_req *q = (struct aw_req *)msg;
        uint8_t *data = msg + sizeof(struct aw_req);
        int rcvid = MsgReceive(g_chid, msg, (int)(sizeof(struct aw_req) + AW_MAX_DATA), NULL);
        int fd, state;
        unsigned gen;
        static int recv_errs, first_req = 1;
        if (rcvid < 0) {
            if (recv_errs++ < 3)
                LOGW(TAG, "requests from libcicaa: MsgReceive failed, errno %d", errno);
            sleep_ms(100);
            continue;
        }
        if (rcvid == 0) /* a pulse */
            continue;
        if (first_req) { /* 0.2: shows in the log that libcicaa reaches us at all */
            first_req = 0;
            LOGI(TAG, "first request from libcicaa (type 0x%x)", q->type);
        }
        pthread_mutex_lock(&g_lock);
        fd = g_fd;
        state = g_state;
        gen = g_gen;
        if (state == AW_ST_CLAIMED && q->type != AW_STATUS)
            g_last_io = mono_ms();
        pthread_mutex_unlock(&g_lock);

        switch (q->type) {
        case AW_STATUS:
            MsgReply(rcvid, state, &gen, sizeof(gen));
            break;
        case AW_CLAIM: {
            int ok = -1;
            pthread_mutex_lock(&g_lock);
            int st_now = g_state, fd_now = g_fd;
            unsigned gen_now = g_gen;
            if (g_state == AW_ST_READY && g_gen == q->gen && g_fd >= 0) {
                g_state = AW_ST_CLAIMED;
                g_claimed_at = g_last_io = mono_ms();
                state_publish();
                ok = 0;
            }
            pthread_mutex_unlock(&g_lock);
            if (ok == 0)
                LOGI(TAG, "Android Auto session on connection %u", q->gen);
            else
                LOGW(TAG, "claim of connection %u refused: state %d, newest connection %u, socket %s", q->gen, st_now,
                     gen_now, fd_now >= 0 ? "open" : "none");
            MsgReply(rcvid, ok, NULL, 0);
            break;
        }
        case AW_RECV: {
            int max = q->a > AW_MAX_DATA ? AW_MAX_DATA : q->a, n;
            if (state != AW_ST_CLAIMED || fd < 0 || max <= 0) {
                MsgReply(rcvid, -1, NULL, 0);
                break;
            }
            n = aw_sock_recv(fd, data, (size_t)max, q->b);
            if (n >= 0) {
                MsgReply(rcvid, n, data, n);
            } else {
                conn_drop(gen, n == -1 ? "the phone ended it" : "receive failed");
                MsgReply(rcvid, -1, NULL, 0);
            }
            break;
        }
        case AW_SEND: {
            int len = q->a;
            if (state != AW_ST_CLAIMED || fd < 0 || len <= 0 || len > AW_MAX_DATA) {
                MsgReply(rcvid, -1, NULL, 0);
                break;
            }
            if (aw_sock_send_all(fd, data, (size_t)len) != 0) {
                conn_drop(gen, "send failed");
                MsgReply(rcvid, -1, NULL, 0);
            } else {
                MsgReply(rcvid, len, NULL, 0);
            }
            break;
        }
        case AW_CLOSE:
            if (state == AW_ST_CLAIMED)
                conn_drop(gen, "session over");
            MsgReply(rcvid, 0, NULL, 0);
            break;
        default:
            MsgError(rcvid, ENOSYS);
            break;
        }
    }
    return NULL;
}

/* ---- Bluetooth: Android Auto's wireless setup ---- */

static size_t pb_varint(uint8_t *p, size_t o, uint32_t v)
{
    while (v >= 0x80u) {
        p[o++] = (uint8_t)(v | 0x80u);
        v >>= 7;
    }
    p[o++] = (uint8_t)v;
    return o;
}

static size_t pb_str(uint8_t *p, size_t o, unsigned field, const char *s)
{
    size_t n = strlen(s);
    p[o++] = (uint8_t)(field << 3 | 2u);
    o = pb_varint(p, o, (uint32_t)n);
    memcpy(p + o, s, n);
    return o + n;
}

static size_t pb_int(uint8_t *p, size_t o, unsigned field, uint32_t v)
{
    p[o++] = (uint8_t)(field << 3);
    return pb_varint(p, o, v);
}

/* [length of the protobuf, 16 bit][message id, 16 bit][protobuf], big-endian. */
static int bt_send_msg(struct cp_stream *s, unsigned id, const uint8_t *pb, size_t n)
{
    uint8_t b[300];
    if (n + 4 > sizeof(b))
        return -1;
    b[0] = (uint8_t)(n >> 8);
    b[1] = (uint8_t)n;
    b[2] = (uint8_t)(id >> 8);
    b[3] = (uint8_t)id;
    memcpy(b + 4, pb, n);
    return s->write(s, b, n + 4);
}

static int read_full(struct cp_stream *s, uint8_t *b, size_t n, int64_t until)
{
    size_t got = 0;
    while (got < n) {
        int64_t left = until - mono_ms();
        int r;
        if (left <= 0)
            return -1;
        r = s->read(s, b + got, n - got, (int)(left > 1000 ? 1000 : left));
        if (r < 0)
            return -1;
        got += (size_t)r;
    }
    return 0;
}

#define WPP_PING 8  /* WifiPingRequest */
#define WPP_PONG 9  /* WifiPingResponse: the request's body as it came, with the phone's timestamp */
#define WPP_BODY 256

/* A phone that asks whether we are still there and hears nothing may end the connection. */
static void bt_pong(struct cp_stream *s, const uint8_t *body, unsigned len)
{
    static int said;
    if (len > WPP_BODY || bt_send_msg(s, WPP_PONG, body, len) != 0)
        LOGW(TAG, "Bluetooth: ping (%u bytes) not answered", len);
    else if (!said++)
        LOGI(TAG, "Bluetooth: the phone pings, answered");
}

/* Returns the message id, -1 on timeout or a closed channel. */
static int bt_read_msg(struct cp_stream *s, int timeout_ms)
{
    uint8_t h[4], body[WPP_BODY];
    int64_t until = mono_ms() + timeout_ms;
    unsigned len, left;
    int id;
    if (read_full(s, h, 4, until) != 0)
        return -1;
    len = left = (unsigned)h[0] << 8 | h[1];
    id = (int)((unsigned)h[2] << 8 | h[3]);
    while (left > 0) { /* only a ping's body is needed: WifiInfoRequest is empty, the others are only logged */
        unsigned k = left > sizeof(body) ? (unsigned)sizeof(body) : left;
        if (read_full(s, body, k, until) != 0)
            return -1;
        left -= k;
    }
    if (id == WPP_PING)
        bt_pong(s, body, len);
    return id;
}

/* The channel after the setup: messages are read to the end, pings answered. One read of up to a second at a time, so
 * that the caller can look whether the access point still runs; what came of a message is kept in m. -1: closed. */
struct bt_kept {
    uint8_t b[4 + WPP_BODY];
    unsigned have, skip;
};
static int bt_keep(struct cp_stream *s, struct bt_kept *m)
{
    unsigned len = m->have >= 4 ? (unsigned)m->b[0] << 8 | m->b[1] : 0, want = m->have < 4 ? 4 : 4 + len;
    int r;
    if (m->skip) { /* a message longer than any we answer */
        r = s->read(s, m->b, m->skip > sizeof(m->b) ? sizeof(m->b) : m->skip, 1000);
        if (r > 0)
            m->skip -= (unsigned)r;
        return r;
    }
    r = s->read(s, m->b + m->have, want - m->have, 1000);
    if (r <= 0)
        return r;
    m->have += (unsigned)r;
    if (m->have < 4)
        return r;
    len = (unsigned)m->b[0] << 8 | m->b[1];
    if (len > WPP_BODY) {
        m->skip = len;
        m->have = 0;
    } else if (m->have == 4 + len) {
        if (((unsigned)m->b[2] << 8 | m->b[3]) == WPP_PING)
            bt_pong(s, m->b + 4, len);
        m->have = 0;
    }
    return r;
}

static void *bt_setup_run(void *arg)
{
    struct cp_stream *s = arg;
    struct cp_wireless *w;
    uint8_t pb[256];
    size_t n;
    int id, done = 0, sent_info = 0;
    char bssid[18];

    pthread_mutex_lock(&g_lock);
    w = g_w;
    pthread_mutex_unlock(&g_lock);
    if (!w) {
        s->close(s);
        return NULL;
    }
    (void)cp_wireless_rotate_if_paired(w); /* a phone that just paired gets a new password */

    n = pb_str(pb, 0, 1, AW_AP_IP);
    n = pb_int(pb, n, 2, AW_TCP_PORT);
    if (bt_send_msg(s, 1, pb, n) != 0) { /* WifiStartRequest */
        LOGW(TAG, "Bluetooth: WifiStartRequest not sent");
        s->close(s);
        return NULL;
    }
    LOGI(TAG, "Bluetooth: WifiStartRequest sent (%s:%d)", AW_AP_IP, AW_TCP_PORT);
    while (!done) {
        id = bt_read_msg(s, 30000);
        if (id < 0) {
            LOGW(TAG, "Bluetooth: the phone did not go on with the wireless setup");
            break;
        }
        switch (id) {
        case 2: { /* WifiInfoRequest -> WifiInfoResponse */
            const uint8_t *b = cp_wireless_bssid(w);
            snprintf(bssid, sizeof(bssid), "%02x:%02x:%02x:%02x:%02x:%02x", b[0], b[1], b[2], b[3], b[4], b[5]);
            n = pb_str(pb, 0, 1, cp_wireless_ssid(w));
            n = pb_str(pb, n, 2, cp_wireless_passphrase(w));
            n = pb_str(pb, n, 3, bssid);
            n = pb_int(pb, n, 4, 8); /* WPA2_PERSONAL */
            n = pb_int(pb, n, 5, 1); /* DYNAMIC */
            if (bt_send_msg(s, 3, pb, n) != 0) {
                LOGW(TAG, "Bluetooth: WifiInfoResponse not sent");
                done = 1;
            } else {
                LOGI(TAG, "Bluetooth: access point sent (SSID '%s', WPA2)", cp_wireless_ssid(w));
                sent_info = 1;
            }
            memset(pb, 0, sizeof(pb));
            break;
        }
        case 7:
            LOGI(TAG, "Bluetooth: WifiStartResponse from the phone");
            break;
        case WPP_PING: /* answered in bt_read_msg */
            break;
        case 6:
            LOGI(TAG, "Bluetooth: WifiConnectStatus from the phone");
            done = sent_info;
            break;
        default:
            LOGI(TAG, "Bluetooth: message %d from the phone (not used)", id);
            break;
        }
    }
    /* 0.2: the channel stays open while the phone is with us. Closed right after WifiConnectStatus (0.1), the phone
     * started the whole wireless setup again within a second and opened a new TCP connection each time (car log
     * 24.12.2026: 20 connections in 40 s). It ends when the phone closes it or the access point stops. */
    if (done && sent_info) {
        struct bt_kept kept;
        int r = 0;
        memset(&kept, 0, sizeof(kept));
        LOGI(TAG, "Bluetooth: Android Auto's channel kept open");
        for (;;) {
            struct cp_wireless *cur;
            pthread_mutex_lock(&g_lock);
            cur = g_w;
            pthread_mutex_unlock(&g_lock);
            if (cur != w)
                break;
            r = bt_keep(s, &kept);
            if (r < 0)
                break;
        }
        LOGI(TAG, "Bluetooth: Android Auto's channel ends (%s)", r < 0 ? "closed" : "access point stops");
    }
    s->close(s);
    return NULL;
}

/* The threads that use a Bluetooth channel, under g_lock: the Bluetooth stack is freed only once they are gone. */
static int g_bt_users;

static void *bt_setup_main(void *arg)
{
    (void)bt_setup_run(arg);
    pthread_mutex_lock(&g_lock);
    g_bt_users--;
    pthread_mutex_unlock(&g_lock);
    return NULL;
}

/* While the access point stops: their channels have ended, so they are gone at once; a send to the dongle that is under
 * way has its time-out first. */
static int on_streams_ended(void *user)
{
    int n = 0;
    (void)user;
    for (int i = 0; i < 400; i++) {
        pthread_mutex_lock(&g_lock);
        n = g_bt_users;
        pthread_mutex_unlock(&g_lock);
        if (n == 0)
            return 1;
        sleep_ms(25);
    }
    LOGW(TAG, "Bluetooth: %d channel(s) did not end in 10 s", n);
    return 0;
}

static void on_rfcomm_ready(void *user, struct cp_stream *stream, const char *peer_mac)
{
    pthread_t t;
    (void)user;
    (void)peer_mac;
    LOGI(TAG, "Bluetooth: the phone opened Android Auto's channel");
    pthread_mutex_lock(&g_lock);
    g_bt_users++;
    pthread_mutex_unlock(&g_lock);
    if (pthread_create(&t, NULL, bt_setup_main, stream) == 0) {
        pthread_detach(t);
    } else {
        pthread_mutex_lock(&g_lock);
        g_bt_users--;
        pthread_mutex_unlock(&g_lock);
        stream->close(stream);
    }
}

static void on_rfcomm_closed(void *user, const char *peer_mac)
{
    (void)user;
    (void)peer_mac;
    LOGI(TAG, "Bluetooth: Android Auto's channel closed");
}

static void on_sta_authorized(void *user, const uint8_t sta[6])
{
    (void)user;
    (void)sta;
    LOGI(TAG, "a phone joined the Wi-Fi");
    pthread_mutex_lock(&g_lock);
    g_joined_at = g_state == AW_ST_NONE ? mono_ms() : 0;
    pthread_mutex_unlock(&g_lock);
}

static void on_sta_disconnected(void *user, const uint8_t sta[6], int why)
{
    (void)user;
    (void)sta;
    LOGI(TAG, "a phone left the Wi-Fi (%d)", why);
    pthread_mutex_lock(&g_lock);
    g_joined_at = 0;
    pthread_mutex_unlock(&g_lock);
}

/* ---- main ---- */

/* Wireless was switched off: ends a wait for the dongle, which can take 2 minutes while it is still a CD-ROM. */
static int switched_off(void)
{
    return access(AW_ON_FILE, F_OK) != 0;
}

/* The wait before the next try, also ended by the switch. */
static void retry_wait(void)
{
    int i;
    starting_set(0);
    for (i = 0; i < 20 && !switched_off(); i++)
        sleep_ms(500);
}

static int other_instance(void)
{
    char b[64];
    int fd = open(AW_IPC_FILE, O_RDONLY), n, pid = 0;
    if (fd < 0)
        return 0;
    n = (int)read(fd, b, sizeof(b) - 1);
    close(fd);
    if (n <= 0)
        return 0;
    b[n] = 0;
    pid = atoi(b);
    return pid > 0 && pid != (int)getpid() && kill(pid, 0) == 0;
}

static int ipc_start(void)
{
    int fd;
    g_chid = ChannelCreate(0);
    if (g_chid < 0)
        return -1;
    for (int i = 0; i < 3; i++) {
        pthread_t t;
        if (pthread_create(&t, NULL, ipc_main, NULL) != 0)
            return -1;
        pthread_detach(t);
    }
    fd = open(AW_IPC_FILE, O_WRONLY | O_CREAT | O_TRUNC, 0644);
    if (fd < 0)
        return -1;
    pthread_mutex_lock(&g_lock);
    g_pubfd = fd;
    state_publish();
    pthread_mutex_unlock(&g_lock);
    return 0;
}

static const char *fw_dir(void)
{
    if (access(AW_FW_DIR_AAP, F_OK) == 0)
        return AW_FW_DIR_AAP;
    return AW_FW_DIR_CPL;
}

int main(int argc, char **argv)
{
    int64_t next_page = 0;
    char said_wait[128] = "";   /* what the last "waiting for the dongle" line said */
    int waits = 0;
    (void)argc;
    (void)argv;
    if (access(AW_ON_FILE, F_OK) != 0)
        return 0;
    if (other_instance())
        return 0;
    log_open();
    LOGI(TAG, "%s", AW_VERSION);
    mkdir(AW_STATE_DIR, 0700);
    if (ipc_start() != 0) {
        LOGE(TAG, "no message channel for libcicaa");
        return 1;
    }
    for (;;) {
        struct cp_rtl_qnx *rtl = NULL;
        struct rtl_usb *wlan = NULL;
        struct bt_hci_usb *bt = NULL;
        struct cp_wireless *w;
        struct cp_wireless_cfg cfg;

        if (access(AW_ON_FILE, F_OK) != 0)
            break;
        int usb = access(AW_IO_USB, F_OK) == 0;
        if (!usb || !cp_rtl_qnx_probe(400)) {
            const char *seen = usb ? cp_rtl_qnx_seen() : "the CIC's USB is not up yet";
            if (strcmp(seen, said_wait) != 0 && waits < 20) { /* again only when it changes */
                snprintf(said_wait, sizeof(said_wait), "%s", seen);
                LOGI(TAG, "waiting for the TP-Link dongle (%s)", said_wait);
                waits++;
            }
            sleep_ms(3000);
            continue;
        }
        said_wait[0] = 0;
        waits = 0;
        LOGI(TAG, "dongle found: starting Wi-Fi and Bluetooth");
        starting_set(1);
        rtl = cp_rtl_qnx_open(mono_ms() + 15000, switched_off, &wlan, &bt);
        if (!rtl || !wlan || !bt) {
            LOGW(TAG, "dongle not opened (%s): again in 10 s", !rtl ? "its Wi-Fi part, see above" : !bt ? "no Bluetooth: a phone could not start" : "no Wi-Fi");
            if (rtl)
                cp_rtl_qnx_close(rtl);
            retry_wait();
            continue;
        }
        memset(&cfg, 0, sizeof(cfg));
        cfg.name = AW_NAME;
        cfg.fw_dir = fw_dir();
        cfg.state_dir = AW_STATE_DIR;
        cfg.channel = wifi_channel();
        cfg.bw_mhz = 40;
        cfg.on_rfcomm_ready = on_rfcomm_ready;
        cfg.on_rfcomm_closed = on_rfcomm_closed;
        cfg.on_streams_ended = on_streams_ended;
        cfg.on_sta_authorized = on_sta_authorized;
        cfg.on_sta_disconnected = on_sta_disconnected;
        w = cp_wireless_start(wlan, bt, &cfg);
        if (!w) {
            LOGW(TAG, "Wi-Fi/Bluetooth start failed at: %s; again in 10 s", cp_wireless_failed_step());
            cp_rtl_qnx_close(rtl);
            retry_wait();
            continue;
        }
        if (listen_start() != 0) {
            cp_wireless_stop(w);
            cp_rtl_qnx_close(rtl);
            retry_wait();
            continue;
        }
        pthread_mutex_lock(&g_lock);
        g_w = w;
        pthread_mutex_unlock(&g_lock);
        starting_set(0);
        LOGI(TAG, "ready: Wi-Fi ok, Bluetooth ok, network '%s' on channel %d; waiting for a phone", cp_wireless_ssid(w),
             cfg.channel);
        cp_wireless_clear_manual_disconnect(w);
        next_page = 0;
        while (!cp_wireless_dongle_gone(w) && access(AW_ON_FILE, F_OK) == 0) {
            int64_t now = mono_ms();
            int state;
            unsigned gen;
            int64_t last, claimed;
            int idle = 0;
            pthread_mutex_lock(&g_lock);
            state = g_state;
            gen = g_gen;
            last = g_last_io;
            claimed = g_claimed_at;
            if (g_joined_at && now - g_joined_at >= AW_JOINED_MS) {
                idle = state == AW_ST_NONE;
                g_joined_at = 0;
            }
            pthread_mutex_unlock(&g_lock);
            if (idle)
                LOGW(TAG, "the phone is on the Wi-Fi for %d s and has not opened Android Auto", AW_JOINED_MS / 1000);
            if (state == AW_ST_CLAIMED && now - last > AW_STALE_MS)
                conn_drop(gen, "nobody reads it (HmiMain restarted?)");
            if (state == AW_ST_CLAIMED)
                cp_wireless_headset(w, now - claimed >= AW_HEADSET_MS ? BT_HEADSET_GO : BT_HEADSET_CALL);
            else
                cp_wireless_headset(w, BT_HEADSET_KEEP);
            if (state == AW_ST_NONE && now >= next_page) {
                (void)cp_wireless_page_phone(w, next_page == 0);
                next_page = now + AW_PAGE_MS;
            }
            sleep_ms(1000);
        }
        LOGI(TAG, "%s: stopping Wi-Fi and Bluetooth", cp_wireless_dongle_gone(w) ? "dongle gone" : "switched off");
        {
            unsigned cur;
            pthread_mutex_lock(&g_lock);
            g_w = NULL;
            g_joined_at = 0;
            cur = g_gen;
            pthread_mutex_unlock(&g_lock);
            conn_drop(cur, "the access point stops");
        }
        cp_wireless_stop(w);
        cp_rtl_qnx_close(rtl);
        sleep_ms(2000);
    }
    LOGI(TAG, "switched off (%s gone): exit", AW_ON_FILE);
    unlink(AW_IPC_FILE);
    return 0;
}
