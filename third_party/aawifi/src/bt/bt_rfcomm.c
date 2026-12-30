/*
 * Minimal Bluetooth RFCOMM (ETSI TS 07.10) with credit-based flow control, several data channels per multiplexer.
 *
 * aawifi: derived from bmw-cic-mmi's bt_rfcomm.c (GPL-3.0), which carried one channel. Frame building, the FCS and
 * the credit rules are theirs; the channel table is new.
 *
 * DLCI = server channel << 1 | D. D is 1 when the server channel lives on the multiplexer's initiator (RFCOMM 5.4):
 * the initiator opening the responder's channel N uses DLCI 2N, the responder opening the initiator's uses 2N+1.
 */
#include "bt_rfcomm.h"

#include <pthread.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#include "cp_log.h"

#define TAG "bt-rfcomm"

#define RF_SABM 0x2fu
#define RF_UA 0x63u
#define RF_DM 0x0fu
#define RF_DISC 0x43u
#define RF_UIH 0xefu
#define RF_PF 0x10u

#define MCC_PN 0x80u
#define MCC_MSC 0xe0u
#define MCC_RPN 0x90u
#define MCC_RLS 0x50u
#define MCC_NSC 0x10u

#define RF_MAX_MTU 660u
#define RF_INIT_CREDITS 7u /* PN has 3 bits for them: 8 would reach the phone as none */
#define RF_RX_BUF_SZ 16384u

/* Reversed CRC-8 table (polynomial 0xE0 = x^8 + x^2 + x + 1). */
static const uint8_t FCS_TAB[256] = {
    0x00, 0x91, 0xe3, 0x72, 0x07, 0x96, 0xe4, 0x75, 0x0e, 0x9f, 0xed, 0x7c, 0x09, 0x98, 0xea, 0x7b,
    0x1c, 0x8d, 0xff, 0x6e, 0x1b, 0x8a, 0xf8, 0x69, 0x12, 0x83, 0xf1, 0x60, 0x15, 0x84, 0xf6, 0x67,
    0x38, 0xa9, 0xdb, 0x4a, 0x3f, 0xae, 0xdc, 0x4d, 0x36, 0xa7, 0xd5, 0x44, 0x31, 0xa0, 0xd2, 0x43,
    0x24, 0xb5, 0xc7, 0x56, 0x23, 0xb2, 0xc0, 0x51, 0x2a, 0xbb, 0xc9, 0x58, 0x2d, 0xbc, 0xce, 0x5f,
    0x70, 0xe1, 0x93, 0x02, 0x77, 0xe6, 0x94, 0x05, 0x7e, 0xef, 0x9d, 0x0c, 0x79, 0xe8, 0x9a, 0x0b,
    0x6c, 0xfd, 0x8f, 0x1e, 0x6b, 0xfa, 0x88, 0x19, 0x62, 0xf3, 0x81, 0x10, 0x65, 0xf4, 0x86, 0x17,
    0x48, 0xd9, 0xab, 0x3a, 0x4f, 0xde, 0xac, 0x3d, 0x46, 0xd7, 0xa5, 0x34, 0x41, 0xd0, 0xa2, 0x33,
    0x54, 0xc5, 0xb7, 0x26, 0x53, 0xc2, 0xb0, 0x21, 0x5a, 0xcb, 0xb9, 0x28, 0x5d, 0xcc, 0xbe, 0x2f,
    0xe0, 0x71, 0x03, 0x92, 0xe7, 0x76, 0x04, 0x95, 0xee, 0x7f, 0x0d, 0x9c, 0xe9, 0x78, 0x0a, 0x9b,
    0xfc, 0x6d, 0x1f, 0x8e, 0xfb, 0x6a, 0x18, 0x89, 0xf2, 0x63, 0x11, 0x80, 0xf5, 0x64, 0x16, 0x87,
    0xd8, 0x49, 0x3b, 0xaa, 0xdf, 0x4e, 0x3c, 0xad, 0xd6, 0x47, 0x35, 0xa4, 0xd1, 0x40, 0x32, 0xa3,
    0xc4, 0x55, 0x27, 0xb6, 0xc3, 0x52, 0x20, 0xb1, 0xca, 0x5b, 0x29, 0xb8, 0xcd, 0x5c, 0x2e, 0xbf,
    0x90, 0x01, 0x73, 0xe2, 0x97, 0x06, 0x74, 0xe5, 0x9e, 0x0f, 0x7d, 0xec, 0x99, 0x08, 0x7a, 0xeb,
    0x8c, 0x1d, 0x6f, 0xfe, 0x8b, 0x1a, 0x68, 0xf9, 0x82, 0x13, 0x61, 0xf0, 0x85, 0x14, 0x66, 0xf7,
    0xa8, 0x39, 0x4b, 0xda, 0xaf, 0x3e, 0x4c, 0xdd, 0xa6, 0x37, 0x45, 0xd4, 0xa1, 0x30, 0x42, 0xd3,
    0xb4, 0x25, 0x57, 0xc6, 0xb3, 0x22, 0x50, 0xc1, 0xba, 0x2b, 0x59, 0xc8, 0xbd, 0x2c, 0x5e, 0xcf,
};

uint8_t bt_rfcomm_fcs(const uint8_t *data, size_t len)
{
    uint8_t fcs = 0xffu;
    for (size_t i = 0; i < len; i++)
        fcs = FCS_TAB[fcs ^ data[i]];
    return (uint8_t)(0xffu - fcs);
}

struct bt_rfcomm;

struct dlc {
    struct cp_stream stream; /* first: a stream pointer is its dlc */
    struct bt_rfcomm *rf;
    int used;
    uint8_t dlci;
    int outgoing;  /* we opened it (the phone's server channel) */
    int sink;      /* incoming data is dropped */
    uint16_t mtu;
    int credit_flow;
    int pn_sent;   /* outgoing: PN out, SABM after its answer */
    int up;        /* SABM/UA done */
    int msc_sent;
    int msc_rx;
    int ready_notified;
    int closed;
    int released;  /* its user closed the stream: the slot may be reused */
    int tx_credits;      /* credits granted by the phone for our TX */
    int rx_credits_held; /* frames we can grant back */
    pthread_cond_t rx_cond;
    pthread_cond_t tx_cond;
    uint8_t *rx_ring;
    size_t rx_head, rx_tail, rx_len;
};

struct bt_rfcomm {
    struct bt_rfcomm_ops ops;
    int initiator;
    int mux_up;
    int mux_sabm_sent;
    int link_closed;
    pthread_mutex_t lock;
    struct dlc dlc[BT_RFCOMM_MAX_DLC];
};

static uint8_t ch_of(uint8_t dlci) { return (uint8_t)(dlci >> 1); }

/* Is this DLCI's server channel on our side? */
static int dlci_is_ours(const struct bt_rfcomm *rf, uint8_t dlci)
{
    /* D = 1: the server is on the initiator. */
    return ((dlci & 1u) != 0) == (rf->initiator != 0);
}

static int list_has(const uint8_t *list, uint8_t ch)
{
    for (int i = 0; i < 4 && list[i]; i++)
        if (list[i] == ch)
            return 1;
    return 0;
}

static struct dlc *dlc_find(struct bt_rfcomm *rf, uint8_t dlci)
{
    for (int i = 0; i < BT_RFCOMM_MAX_DLC; i++)
        if (rf->dlc[i].used && rf->dlc[i].dlci == dlci)
            return &rf->dlc[i];
    return NULL;
}

static int stream_read(struct cp_stream *s, uint8_t *buf, size_t len, int timeout_ms);
static int stream_write(struct cp_stream *s, const uint8_t *buf, size_t len);
static void stream_close(struct cp_stream *s);

/* Under rf->lock. A slot is reused only once its stream is closed (its reader may still be in it until then). */
static struct dlc *dlc_new(struct bt_rfcomm *rf, uint8_t dlci, int outgoing)
{
    struct dlc *d = dlc_find(rf, dlci);
    if (d && !d->closed)
        return d;
    if (d && d->ready_notified && !d->released)
        d = NULL; /* its user may still read it: another slot */
    for (int i = 0; i < BT_RFCOMM_MAX_DLC && !d; i++) {
        struct dlc *c = &rf->dlc[i];
        if (!c->used || (c->closed && (c->released || !c->ready_notified)))
            d = c;
    }
    if (!d)
        return NULL;
    uint8_t *ring = d->rx_ring;
    pthread_cond_t rc = d->rx_cond, tc = d->tx_cond;
    memset(d, 0, sizeof(*d));
    d->rx_ring = ring;
    d->rx_cond = rc;
    d->tx_cond = tc;
    d->stream.read = stream_read;
    d->stream.write = stream_write;
    d->stream.close = stream_close;
    d->rf = rf;
    d->used = 1;
    d->dlci = dlci;
    d->outgoing = outgoing;
    d->sink = outgoing || list_has(rf->ops.sink_ch, ch_of(dlci)); /* aawifi: our only outgoing channel is the Headset */
    d->mtu = RF_MAX_MTU;
    return d;
}

static int send_frame(struct bt_rfcomm *rf, uint8_t dlci, int cr, uint8_t ctrl, int has_credits,
                      uint8_t credits, const uint8_t *payload, size_t plen)
{
    uint8_t buf[RF_MAX_MTU + 16];
    size_t o = 0;
    if (plen > RF_MAX_MTU)
        return -1;
    buf[o++] = (uint8_t)((dlci << 2) | (cr ? 0x02u : 0x00u) | 0x01u);
    buf[o++] = (uint8_t)(ctrl | (has_credits ? RF_PF : 0u));
    if (plen <= 127u) {
        buf[o++] = (uint8_t)((plen << 1) | 0x01u);
    } else {
        buf[o++] = (uint8_t)((plen & 0x7fu) << 1);
        buf[o++] = (uint8_t)(plen >> 7);
    }
    if (has_credits)
        buf[o++] = credits;
    if (plen && payload) {
        memcpy(buf + o, payload, plen);
        o += plen;
    }
    /* FCS covers 2 bytes for UIH, 3 bytes for SABM/UA/DM/DISC. */
    size_t fcs_len = ((ctrl & ~RF_PF) == RF_UIH) ? 2u : 3u;
    buf[o++] = bt_rfcomm_fcs(buf, fcs_len);
    return rf->ops.tx ? rf->ops.tx(rf->ops.user, buf, o) : -1;
}

/* Commands carry C/R = 1 from the initiator, responses the opposite (07.10 5.2.1.2). */
static int send_cmd_frame(struct bt_rfcomm *rf, uint8_t dlci, uint8_t ctrl)
{
    return send_frame(rf, dlci, rf->initiator, ctrl, 0, 0, NULL, 0);
}
static int send_rsp_frame(struct bt_rfcomm *rf, uint8_t dlci, uint8_t ctrl)
{
    return send_frame(rf, dlci, !rf->initiator, ctrl, 0, 0, NULL, 0);
}

static int send_mcc(struct bt_rfcomm *rf, uint8_t type, int cr_mcc, const uint8_t *val, size_t vlen)
{
    uint8_t mcc[64];
    if (vlen + 2 > sizeof(mcc))
        return -1;
    mcc[0] = (uint8_t)(type | (cr_mcc ? 0x02u : 0x00u) | 0x01u);
    mcc[1] = (uint8_t)((vlen << 1) | 0x01u);
    if (vlen)
        memcpy(mcc + 2, val, vlen);
    /* UIH on DLCI 0: address C/R as for commands from our side. */
    return send_frame(rf, 0, rf->initiator, RF_UIH, 0, 0, mcc, vlen + 2);
}

static void send_pn_cmd(struct bt_rfcomm *rf, uint8_t dlci, uint16_t mtu)
{
    uint8_t pn[8];
    pn[0] = dlci & 0x3fu;
    pn[1] = 0xf0u; /* I-frames (0) + credit flow control request (0xF0) */
    pn[2] = 0;     /* priority */
    pn[3] = 0;     /* T1 */
    pn[4] = (uint8_t)(mtu & 0xffu);
    pn[5] = (uint8_t)(mtu >> 8);
    pn[6] = 0; /* N2 */
    pn[7] = (uint8_t)RF_INIT_CREDITS;
    (void)send_mcc(rf, MCC_PN, 1, pn, sizeof(pn));
}

static void send_msc(struct bt_rfcomm *rf, uint8_t dlci, int is_cmd)
{
    uint8_t msc[2];
    msc[0] = (uint8_t)((dlci << 2) | 0x03u);
    msc[1] = 0x8du; /* EA=1, DV=1, RTR=1, RTC=1 */
    (void)send_mcc(rf, MCC_MSC, is_cmd, msc, sizeof(msc));
}

/* Outgoing channels wait for the multiplexer: their PN goes out once it is up. */
static void start_pending(struct bt_rfcomm *rf)
{
    uint8_t todo[BT_RFCOMM_MAX_DLC];
    uint16_t mtu[BT_RFCOMM_MAX_DLC];
    int n = 0;
    pthread_mutex_lock(&rf->lock);
    for (int i = 0; i < BT_RFCOMM_MAX_DLC; i++) {
        struct dlc *d = &rf->dlc[i];
        if (d->used && !d->closed && d->outgoing && !d->pn_sent && !d->up) {
            d->pn_sent = 1;
            todo[n] = d->dlci;
            mtu[n++] = d->mtu;
        }
    }
    pthread_mutex_unlock(&rf->lock);
    for (int i = 0; i < n; i++)
        send_pn_cmd(rf, todo[i], mtu[i]);
}

static void maybe_notify_ready(struct bt_rfcomm *rf, uint8_t dlci)
{
    struct dlc *d;
    int notify = 0;
    pthread_mutex_lock(&rf->lock);
    d = dlc_find(rf, dlci);
    if (d && d->up && d->msc_sent && d->msc_rx && !d->ready_notified && !d->closed) {
        d->ready_notified = 1;
        notify = 1;
    }
    pthread_mutex_unlock(&rf->lock);
    if (notify) {
        LOGI(TAG, "RFCOMM channel %u ready (%s, dlci=%u mtu=%u credits=%d)", (unsigned)ch_of(dlci),
             d->outgoing ? "ours to the phone" : "the phone's to us", (unsigned)dlci, (unsigned)d->mtu,
             d->tx_credits);
        if (rf->ops.on_ready)
            rf->ops.on_ready(rf->ops.user, &d->stream, ch_of(dlci), d->outgoing);
    }
}

/* Closes one channel's stream (DISC or DM from the phone). */
static void dlc_down(struct bt_rfcomm *rf, uint8_t dlci)
{
    struct dlc *d;
    int was = 0, out = 0;
    pthread_mutex_lock(&rf->lock);
    d = dlc_find(rf, dlci);
    if (d && !d->closed) {
        was = d->ready_notified;
        out = d->outgoing;
        d->closed = 1;
        pthread_cond_broadcast(&d->rx_cond);
        pthread_cond_broadcast(&d->tx_cond);
    }
    pthread_mutex_unlock(&rf->lock);
    if (d) {
        LOGI(TAG, "RFCOMM channel %u closed by the phone", (unsigned)ch_of(dlci));
        if (was && rf->ops.on_closed)
            rf->ops.on_closed(rf->ops.user, ch_of(dlci), out);
    }
}

static void handle_mcc(struct bt_rfcomm *rf, const uint8_t *data, size_t len)
{
    if (len < 2)
        return;
    uint8_t type = data[0] & 0xfcu;
    int is_cmd = (data[0] & 0x02u) != 0;
    size_t vlen = data[1] >> 1;
    if (2u + vlen > len)
        return;
    const uint8_t *val = data + 2;

    if (type == MCC_PN && vlen >= 8) {
        uint8_t dlci = val[0] & 0x3fu;
        uint16_t peer_mtu = (uint16_t)(val[4] | ((uint16_t)val[5] << 8));
        if (is_cmd) {
            uint8_t rsp[8];
            struct dlc *d;
            int ok;
            pthread_mutex_lock(&rf->lock);
            ok = dlci_is_ours(rf, dlci) && list_has(rf->ops.local_ch, ch_of(dlci));
            d = ok ? dlc_new(rf, dlci, 0) : dlc_find(rf, dlci);
            memcpy(rsp, val, 8);
            if (d) {
                if (peer_mtu >= 23 && peer_mtu < d->mtu)
                    d->mtu = peer_mtu;
                if ((val[1] & 0xf0u) == 0xf0u) {
                    rsp[1] = 0xe0u; /* credit flow granted */
                    d->credit_flow = 1;
                    d->tx_credits = val[7];
                    rsp[7] = (uint8_t)RF_INIT_CREDITS;
                } else {
                    rsp[1] = 0;
                    rsp[7] = 0;
                }
                rsp[4] = (uint8_t)(d->mtu & 0xffu);
                rsp[5] = (uint8_t)(d->mtu >> 8);
            }
            pthread_mutex_unlock(&rf->lock);
            if (!d) {
                LOGW(TAG, "the phone negotiates channel %u, which we do not offer", (unsigned)ch_of(dlci));
                (void)send_rsp_frame(rf, dlci, RF_DM | RF_PF);
                return;
            }
            (void)send_mcc(rf, MCC_PN, 0, rsp, sizeof(rsp));
        } else {
            /* PN response to our PN command: now SABM on the data DLCI. */
            struct dlc *d;
            pthread_mutex_lock(&rf->lock);
            d = dlc_find(rf, dlci);
            if (d) {
                if (peer_mtu >= 23 && peer_mtu < d->mtu)
                    d->mtu = peer_mtu;
                if ((val[1] & 0xf0u) == 0xe0u) {
                    d->credit_flow = 1;
                    d->tx_credits = val[7];
                }
            }
            pthread_mutex_unlock(&rf->lock);
            if (d)
                (void)send_cmd_frame(rf, dlci, RF_SABM | RF_PF);
        }
    } else if (type == MCC_MSC && vlen >= 2) {
        uint8_t dlci = val[0] >> 2;
        if (is_cmd) {
            int send = 0;
            (void)send_mcc(rf, MCC_MSC, 0, val, vlen); /* echo as the response */
            pthread_mutex_lock(&rf->lock);
            struct dlc *d = dlc_find(rf, dlci);
            if (d) {
                d->msc_rx = 1;
                if (!d->msc_sent) {
                    d->msc_sent = 1;
                    send = 1;
                }
            }
            pthread_mutex_unlock(&rf->lock);
            if (send)
                send_msc(rf, dlci, 1);
        }
        maybe_notify_ready(rf, dlci);
    } else if (type == MCC_RPN && is_cmd) {
        (void)send_mcc(rf, MCC_RPN, 0, val, vlen); /* echo with the defaults */
    } else if (type == MCC_RLS && is_cmd) {
        (void)send_mcc(rf, MCC_RLS, 0, val, vlen);
    } else if (is_cmd) {
        uint8_t nsc = data[0];
        (void)send_mcc(rf, MCC_NSC, 0, &nsc, 1);
    }
}

void bt_rfcomm_input(struct bt_rfcomm *rf, const uint8_t *data, size_t len)
{
    if (!rf || !data || len < 4)
        return;
    uint8_t addr = data[0];
    uint8_t ctrl = data[1];
    uint8_t dlci = addr >> 2;
    uint8_t ftype = ctrl & ~RF_PF;
    int pf = (ctrl & RF_PF) != 0;

    size_t hdr_len = 3;
    size_t plen;
    if (data[2] & 0x01u) {
        plen = data[2] >> 1;
    } else {
        if (len < 5)
            return;
        plen = (size_t)(data[2] >> 1) | ((size_t)data[3] << 7);
        hdr_len = 4;
    }
    int cflow = 0;
    if (ftype == RF_UIH && pf && dlci != 0) {
        pthread_mutex_lock(&rf->lock);
        struct dlc *d = dlc_find(rf, dlci);
        cflow = d && d->credit_flow;
        pthread_mutex_unlock(&rf->lock);
    }
    size_t extra_credit = cflow ? 1u : 0u;
    if (hdr_len + extra_credit + plen + 1u > len)
        return;

    size_t fcs_cover = (ftype == RF_UIH) ? 2u : hdr_len;
    if (data[hdr_len + extra_credit + plen] != bt_rfcomm_fcs(data, fcs_cover)) {
        LOGW(TAG, "RFCOMM bad FCS on dlci=%u ctrl=0x%02x", (unsigned)dlci, (unsigned)ctrl);
        return;
    }
    const uint8_t *payload = data + hdr_len + extra_credit;

    if (ftype == RF_SABM) {
        if (dlci == 0) {
            (void)send_rsp_frame(rf, 0, RF_UA | RF_PF);
            rf->mux_up = 1;
            start_pending(rf);
            return;
        }
        struct dlc *d;
        int send_msc_now = 0;
        pthread_mutex_lock(&rf->lock);
        d = (dlci_is_ours(rf, dlci) && list_has(rf->ops.local_ch, ch_of(dlci))) ? dlc_new(rf, dlci, 0) : NULL;
        if (d) {
            d->up = 1;
            if (!d->msc_sent) {
                d->msc_sent = 1;
                send_msc_now = 1;
            }
        }
        pthread_mutex_unlock(&rf->lock);
        if (!d) {
            LOGW(TAG, "the phone opens channel %u (dlci %u), which we do not offer", (unsigned)ch_of(dlci),
                 (unsigned)dlci);
            (void)send_rsp_frame(rf, dlci, RF_DM | RF_PF);
            return;
        }
        (void)send_rsp_frame(rf, dlci, RF_UA | RF_PF);
        if (send_msc_now)
            send_msc(rf, dlci, 1);
        maybe_notify_ready(rf, dlci);
    } else if (ftype == RF_UA) {
        if (dlci == 0) {
            if (!rf->mux_up) {
                rf->mux_up = 1;
                start_pending(rf);
            }
            return;
        }
        int send_msc_now = 0;
        pthread_mutex_lock(&rf->lock);
        struct dlc *d = dlc_find(rf, dlci);
        if (d && !d->up && !d->closed) {
            d->up = 1;
            if (!d->msc_sent) {
                d->msc_sent = 1;
                send_msc_now = 1;
            }
        }
        pthread_mutex_unlock(&rf->lock);
        if (send_msc_now)
            send_msc(rf, dlci, 1);
        maybe_notify_ready(rf, dlci);
    } else if (ftype == RF_DISC) {
        (void)send_rsp_frame(rf, dlci, RF_UA | RF_PF);
        if (dlci == 0) {
            bt_rfcomm_link_down(rf);
            if (rf->ops.on_closed)
                rf->ops.on_closed(rf->ops.user, 0, 0);
        } else {
            dlc_down(rf, dlci);
        }
    } else if (ftype == RF_DM) {
        if (dlci == 0) {
            bt_rfcomm_link_down(rf);
            if (rf->ops.on_closed)
                rf->ops.on_closed(rf->ops.user, 0, 0);
        } else {
            LOGW(TAG, "the phone refused or closed channel %u (DM)", (unsigned)ch_of(dlci));
            dlc_down(rf, dlci);
        }
    } else if (ftype == RF_UIH) {
        if (dlci == 0) {
            handle_mcc(rf, payload, plen);
            return;
        }
        int send_credits = 0;
        pthread_mutex_lock(&rf->lock);
        struct dlc *d = dlc_find(rf, dlci);
        if (!d || d->closed) {
            pthread_mutex_unlock(&rf->lock);
            return;
        }
        if (extra_credit) {
            uint8_t c = data[hdr_len];
            if (c) {
                d->tx_credits += c;
                pthread_cond_broadcast(&d->tx_cond);
            }
        }
        if (plen > 0) {
            if (!d->sink) {
                for (size_t i = 0; i < plen && d->rx_len < RF_RX_BUF_SZ; i++) {
                    d->rx_ring[d->rx_tail] = payload[i];
                    d->rx_tail = (d->rx_tail + 1u) % RF_RX_BUF_SZ;
                    d->rx_len++;
                }
                pthread_cond_broadcast(&d->rx_cond);
            }
            if (d->credit_flow) {
                d->rx_credits_held++;
                if (d->sink || (d->rx_credits_held >= 4 && RF_RX_BUF_SZ - d->rx_len >= d->mtu * 4u)) {
                    send_credits = d->rx_credits_held;
                    d->rx_credits_held = 0;
                }
            }
        }
        pthread_mutex_unlock(&rf->lock);
        if (send_credits > 0)
            (void)send_frame(rf, dlci, rf->initiator, RF_UIH, 1, (uint8_t)send_credits, NULL, 0);
    }
}

/* ---- cp_stream implementation, one per channel ---- */

static int stream_read(struct cp_stream *s, uint8_t *buf, size_t len, int timeout_ms)
{
    struct dlc *d = (struct dlc *)s;
    struct bt_rfcomm *rf = d->rf;
    struct timespec ts;
    int send_credits = 0;
    size_t got = 0;

    if (!len)
        return 0;
    if (timeout_ms >= 0) {
        clock_gettime(CLOCK_MONOTONIC, &ts);
        ts.tv_sec += timeout_ms / 1000;
        ts.tv_nsec += (long)(timeout_ms % 1000) * 1000000L;
        if (ts.tv_nsec >= 1000000000L) {
            ts.tv_sec++;
            ts.tv_nsec -= 1000000000L;
        }
    }
    pthread_mutex_lock(&rf->lock);
    while (d->rx_len == 0 && !d->closed) {
        if (timeout_ms == 0)
            break;
        int rc = timeout_ms < 0 ? pthread_cond_wait(&d->rx_cond, &rf->lock)
                                : pthread_cond_timedwait(&d->rx_cond, &rf->lock, &ts);
        if (rc != 0)
            break;
    }
    while (got < len && d->rx_len > 0) {
        buf[got++] = d->rx_ring[d->rx_head];
        d->rx_head = (d->rx_head + 1u) % RF_RX_BUF_SZ;
        d->rx_len--;
    }
    int is_closed = d->closed;
    if (d->credit_flow && d->rx_credits_held > 0 && !d->closed && RF_RX_BUF_SZ - d->rx_len >= d->mtu * 2u) {
        send_credits = d->rx_credits_held;
        d->rx_credits_held = 0;
    }
    uint8_t dlci = d->dlci;
    pthread_mutex_unlock(&rf->lock);

    if (send_credits > 0)
        (void)send_frame(rf, dlci, rf->initiator, RF_UIH, 1, (uint8_t)send_credits, NULL, 0);
    if (got > 0)
        return (int)got;
    return is_closed ? -1 : 0;
}

static int stream_write(struct cp_stream *s, const uint8_t *buf, size_t len)
{
    struct dlc *d = (struct dlc *)s;
    struct bt_rfcomm *rf = d->rf;
    size_t off = 0;

    while (off < len) {
        size_t chunk = len - off;
        pthread_mutex_lock(&rf->lock);
        if (chunk > d->mtu)
            chunk = d->mtu;
        while (d->credit_flow && d->tx_credits <= 0 && !d->closed) {
            struct timespec ts;
            clock_gettime(CLOCK_MONOTONIC, &ts);
            ts.tv_sec += 5;
            if (pthread_cond_timedwait(&d->tx_cond, &rf->lock, &ts) != 0)
                break;
        }
        if (d->closed || (d->credit_flow && d->tx_credits <= 0)) {
            pthread_mutex_unlock(&rf->lock);
            return -1;
        }
        if (d->credit_flow)
            d->tx_credits--;
        uint8_t dlci = d->dlci;
        pthread_mutex_unlock(&rf->lock);

        if (send_frame(rf, dlci, rf->initiator, RF_UIH, 0, 0, buf + off, chunk) != 0)
            return -1;
        off += chunk;
    }
    return 0;
}

static void stream_close(struct cp_stream *s)
{
    struct dlc *d = (struct dlc *)s;
    struct bt_rfcomm *rf = d->rf;
    int send_disc;
    uint8_t dlci;
    pthread_mutex_lock(&rf->lock);
    send_disc = !d->closed && d->up && !rf->link_closed;
    d->closed = 1;
    d->released = 1;
    dlci = d->dlci;
    pthread_cond_broadcast(&d->rx_cond);
    pthread_cond_broadcast(&d->tx_cond);
    pthread_mutex_unlock(&rf->lock);
    if (send_disc)
        (void)send_cmd_frame(rf, dlci, RF_DISC | RF_PF);
}

struct bt_rfcomm *bt_rfcomm_create(int initiator, const struct bt_rfcomm_ops *ops)
{
    struct bt_rfcomm *rf;
    pthread_condattr_t ca;
    if (!ops)
        return NULL;
    rf = calloc(1, sizeof(*rf));
    if (!rf)
        return NULL;
    rf->initiator = initiator ? 1 : 0;
    rf->ops = *ops;
    pthread_mutex_init(&rf->lock, NULL);
    pthread_condattr_init(&ca);
    pthread_condattr_setclock(&ca, CLOCK_MONOTONIC);
    for (int i = 0; i < BT_RFCOMM_MAX_DLC; i++) {
        rf->dlc[i].rx_ring = malloc(RF_RX_BUF_SZ);
        pthread_cond_init(&rf->dlc[i].rx_cond, &ca);
        pthread_cond_init(&rf->dlc[i].tx_cond, &ca);
        if (!rf->dlc[i].rx_ring) {
            pthread_condattr_destroy(&ca);
            bt_rfcomm_destroy(rf);
            return NULL;
        }
    }
    pthread_condattr_destroy(&ca);
    return rf;
}

int bt_rfcomm_connect(struct bt_rfcomm *rf, uint8_t remote_channel)
{
    uint8_t dlci;
    int mux, sabm = 0;
    struct dlc *d;
    if (!rf || remote_channel < 1 || remote_channel > 30)
        return -1;
    /* The phone's server: D = 1 when the phone is the initiator. */
    dlci = (uint8_t)((remote_channel << 1) | (rf->initiator ? 0u : 1u));
    pthread_mutex_lock(&rf->lock);
    d = dlc_new(rf, dlci, 1);
    mux = rf->mux_up;
    if (!mux && rf->initiator && !rf->mux_sabm_sent) {
        rf->mux_sabm_sent = 1;
        sabm = 1;
    }
    pthread_mutex_unlock(&rf->lock);
    if (!d)
        return -1;
    if (sabm)
        return send_cmd_frame(rf, 0, RF_SABM | RF_PF);
    if (mux)
        start_pending(rf);
    return 0;
}

int bt_rfcomm_has(struct bt_rfcomm *rf, uint8_t server_ch, int outgoing)
{
    int has = 0;
    if (!rf)
        return 0;
    pthread_mutex_lock(&rf->lock);
    for (int i = 0; i < BT_RFCOMM_MAX_DLC; i++) {
        struct dlc *d = &rf->dlc[i];
        if (d->used && !d->closed && ch_of(d->dlci) == server_ch && d->outgoing == (outgoing != 0))
            has = 1;
    }
    pthread_mutex_unlock(&rf->lock);
    return has;
}

void bt_rfcomm_link_down(struct bt_rfcomm *rf)
{
    if (!rf)
        return;
    pthread_mutex_lock(&rf->lock);
    rf->link_closed = 1;
    for (int i = 0; i < BT_RFCOMM_MAX_DLC; i++) {
        struct dlc *d = &rf->dlc[i];
        d->closed = 1;
        pthread_cond_broadcast(&d->rx_cond);
        pthread_cond_broadcast(&d->tx_cond);
    }
    pthread_mutex_unlock(&rf->lock);
}

void bt_rfcomm_destroy(struct bt_rfcomm *rf)
{
    if (!rf)
        return;
    bt_rfcomm_link_down(rf);
    for (int i = 0; i < BT_RFCOMM_MAX_DLC; i++) {
        pthread_cond_destroy(&rf->dlc[i].rx_cond);
        pthread_cond_destroy(&rf->dlc[i].tx_cond);
        free(rf->dlc[i].rx_ring);
    }
    pthread_mutex_destroy(&rf->lock);
    free(rf);
}
