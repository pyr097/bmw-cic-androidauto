/*
 * Minimal Bluetooth RFCOMM (ETSI TS 07.10) multiplexer with credit-based flow control.
 *
 * aawifi (wireless Android Auto): derived from bmw-cic-mmi's single-channel bt_rfcomm (GPL-3.0). One multiplexer
 * carries several data channels (DLCs) at once: the phone's Headset Audio Gateway that we open (it makes the phone
 * start Android Auto's wireless setup) and Android Auto's own channel that the phone opens to us.
 */
#ifndef BT_RFCOMM_H
#define BT_RFCOMM_H

#include <stddef.h>
#include <stdint.h>

#include "cp_stream.h"

#define BT_RFCOMM_MAX_DLC 4

struct bt_rfcomm;

typedef int (*bt_rfcomm_l2cap_tx_fn)(void *user, const uint8_t *frame, size_t len);
/* A channel is up. server_ch: its server channel (ours when outgoing == 0, the phone's when outgoing == 1). */
typedef void (*bt_rfcomm_ready_fn)(void *user, struct cp_stream *stream, uint8_t server_ch, int outgoing);
/* A channel went down (DISC/DM), or the whole multiplexer (server_ch 0). */
typedef void (*bt_rfcomm_closed_fn)(void *user, uint8_t server_ch, int outgoing);

struct bt_rfcomm_ops {
    bt_rfcomm_l2cap_tx_fn tx;
    bt_rfcomm_ready_fn on_ready;
    bt_rfcomm_closed_fn on_closed;
    void *user;
    /* Our server channels a phone may open (others get DM). 0 ends the list. */
    uint8_t local_ch[4];
    /* Channels whose incoming data is thrown away (credits go back at once): they only have to stay open. */
    uint8_t sink_ch[4];
};

/* initiator=1: we opened the L2CAP channel (we start the multiplexer); 0: the phone did. */
struct bt_rfcomm *bt_rfcomm_create(int initiator, const struct bt_rfcomm_ops *ops);
void bt_rfcomm_destroy(struct bt_rfcomm *rf);

/* Opens a data channel to the phone's server channel (1..30); starts the multiplexer first if we are its initiator
 * and it is not up yet. */
int bt_rfcomm_connect(struct bt_rfcomm *rf, uint8_t remote_channel);

/* 1 if a channel to/from this server channel is open or being opened. */
int bt_rfcomm_has(struct bt_rfcomm *rf, uint8_t server_ch, int outgoing);

/* Feeds one incoming L2CAP payload on PSM 0x0003 into RFCOMM. */
void bt_rfcomm_input(struct bt_rfcomm *rf, const uint8_t *data, size_t len);

/* The underlying L2CAP/ACL link dropped: every stream's readers and writers get -1. */
void bt_rfcomm_link_down(struct bt_rfcomm *rf);

/* ETSI TS 07.10 CRC-8 FCS, exposed for unit tests. */
uint8_t bt_rfcomm_fcs(const uint8_t *data, size_t len);

#endif
