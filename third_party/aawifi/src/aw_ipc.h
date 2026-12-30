/*
 * aw_ipc.h - how libcicaa (inside HmiMain) reaches aawifi's phone connection.
 * SPDX-License-Identifier: MIT (shared by aawifi, GPL-3.0, and libcicaa, PolyForm Noncommercial: protocol only).
 *
 * QNX native messages, no sockets: aawifi creates a channel and keeps "<pid> <chid> <state> <generation>\n" in
 * AW_IPC_FILE (fixed width, rewritten in place at each change). A poll from HmiMain's HMI thread only reads that file;
 * the session's own thread attaches to the channel (ConnectAttach) and sends one request per call. Every request starts
 * with struct aw_req. The reply's status (MsgSend's return value) is the result; data follows in the reply buffer.
 *
 *   AW_STATUS                   -> state (AW_ST_*); reply data: uint32 generation of the phone connection
 *   AW_CLAIM  gen=generation    -> 0: the connection is the client's now, -1: gone or another one
 *   AW_RECV   a=max, b=timeout  -> bytes (>0) in the reply, 0: nothing within timeout ms, -1: the phone left
 *   AW_SEND   a=len, data       -> len, or -1: the phone left
 *   AW_CLOSE                    -> 0: the connection is closed (session over)
 */
#ifndef AW_IPC_H
#define AW_IPC_H

#define AW_IPC_FILE "/dev/shmem/aawifi.chan"
#define AW_ON_FILE "/mnt/hbdebug/aap/aawifi.on" /* the switch: the TP-Link dongle belongs to Android Auto */
#define AW_TCP_PORT 5288

#define AW_STATUS 0x4101
#define AW_CLAIM 0x4102
#define AW_RECV 0x4103
#define AW_SEND 0x4104
#define AW_CLOSE 0x4105

#define AW_ST_NONE 0    /* no phone on the Wi-Fi's TCP port */
#define AW_ST_READY 1   /* a phone is connected, nobody has claimed it */
#define AW_ST_CLAIMED 2 /* a session runs on it */
#define AW_ST_STARTING 3 /* as NONE, and the dongle is not ready yet: up to 2 minutes when it starts as a CD-ROM */

#define AW_MAX_DATA 32768

struct aw_req {
    unsigned short type;
    unsigned short zero;
    int a;
    int b;
    unsigned gen;
};

#endif
