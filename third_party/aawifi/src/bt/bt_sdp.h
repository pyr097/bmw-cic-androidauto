/*
 * Minimal Bluetooth SDP server & client (aawifi, wireless Android Auto; from bmw-cic-mmi's bt_sdp, GPL-3.0):
 *   - Server: Android Auto wireless (UUID 4de17a00-52cb-11e6-bdf4-0800200c9a66) on RFCOMM channel BT_SDP_AA_CH,
 *     Headset (HSP HS) on BT_SDP_HS_CH, Device ID.
 *   - Client: asks the phone for a service's RFCOMM channel (the Headset Audio Gateway, 0x1112).
 */
#ifndef BT_SDP_H
#define BT_SDP_H

#include <stddef.h>
#include <stdint.h>

#define BT_SDP_AA_CH 8u
#define BT_SDP_HS_CH 9u
#define BT_UUID16_HSP_AG 0x1112u

extern const uint8_t BT_UUID_AA_WIRELESS[16]; /* big-endian */

/* Handles an incoming SDP request PDU from the remote phone and writes an SDP
 * response PDU into out. Returns response length (> 0) or 0 on malformed PDU. */
size_t bt_sdp_server_handle(const uint8_t *req, size_t req_len, uint8_t *out, size_t out_cap);

/* Builds an SDP ServiceSearchAttributeRequest (0x06) for a 16-bit service UUID's ProtocolDescriptorList (0x0004).
 * Returns PDU length. */
size_t bt_sdp_client_build_req16(uint16_t tid, uint16_t uuid16, uint8_t *out, size_t out_cap);

/* Parses an SDP ServiceSearchAttributeResponse (0x07) and extracts the RFCOMM
 * channel (1..30) associated with Protocol UUID 0x0003.
 * Returns channel (1..30), or -1 if not found / error. */
int bt_sdp_client_parse_rfcomm_ch(const uint8_t *rsp, size_t rsp_len);

#endif
