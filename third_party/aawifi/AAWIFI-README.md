# aawifi – wireless Android Auto for BMW CIC (TP-Link Archer T2UB Nano, T600UB Nano)

aawifi is a separate program for the BMW CIC (QNX 6.3.2, SH4). It drives the TP-Link Archer T2UB Nano or T600UB Nano
(Realtek RTL8821CU, Wi-Fi and Bluetooth on one USB stick) and lets an Android phone start Android Auto over Wi-Fi.
The Android Auto session itself still runs in AAPlugin's libcicaa; aawifi only carries the phone's TCP stream.

Experimental. How to use it: https://github.com/pyr097/bmw-cic-androidauto/blob/main/docs/guide/wireless.md

## Changes in 0.8

- `bt/bt_stack.c` (`bt_stack_headset`), `aw_main.c`: our Headset connection to the phone is closed once a session has run for
  10 s, or at the first call after it began, and opened again when the session is over. With it open the phone picked us for
  calls, which we refuse. While a session runs the phone is not paged.
- `aw_main.c`: the channel comes from `/mnt/hbdebug/aap/wifichannel.txt` (36 or 149; no file: 36). After frvnzz's change for
  CarPlay (https://github.com/frvnzz/bmw-cic-mmi, commit 621438a).

## Changes in 0.7

- The log says what io-usb reports while the dongle is missing, which part of it did not open, when everything is ready,
  and when a phone stays on the Wi-Fi for 10 s without opening Android Auto. Idea: Emilian Covrig's wireless work
  (https://github.com/VelvetyWhite/bmw-cic-androidauto, branch wireless-draft); no code copied.

## Changes in 0.6

- `bt/bt_stack.c`: a SCO or eSCO link (the sound of a call) is refused. Before it was accepted with nothing to play it, and
  a SCO link's "connection complete" replaced the phone's own link.
- `bt/bt_stack.c`, `wireless/cp_wireless.*`, `aw_main.c`: the Bluetooth stack is freed only after the threads that use its
  channels have ended (`on_streams_ended`). Both learnt from Emilian Covrig's wireless work
  (https://github.com/VelvetyWhite/bmw-cic-androidauto, branch wireless-draft); no code copied.

## Changes in 0.5

- `wireless/ap_mlme.*`, `wireless/ap_wpa2.*` as in bmw-cic-mmi's release 2026.12.19 (bc395d98): an unanswered WPA2
  handshake message is sent again, up to four times, then the phone is deauthenticated; the reason a phone gives for
  leaving is logged.
- `bt/bt_sdp.c`: nested service replies are followed eight levels deep at most (zedspeirs-main/bmw-cic-mmi, part of 562b824).

## Changes in 0.4

- lwIP's timers and receive timeouts wait on CLOCK_MONOTONIC on the CIC too (`lwip_port/sys_arch.c`). Before, a CIC
  clock set back while driving stopped them for as long, and a quiet phone was then taken for gone after 15 s.
- The phone's pings on Android Auto's Bluetooth channel are answered. That it sends them was learnt from Emilian Covrig's
  wireless work (https://github.com/VelvetyWhite/bmw-cic-androidauto, branch wireless-draft); no code copied.
- The log starts over at 1 MB. Before, each line after the limit wrote a file of 2 MB again.

## Changes in 0.3

- USB driver of bmw-cic-mmi as of commit 39e26192 (#256, #339): the eject of a stick that starts as a CD-ROM
  (0bda:1a2b) also goes through the CIC's devb-umass, and is sent again when the stick did not react.
- SDP length check of commit 54bc94ac (#296).
- State `AW_ST_STARTING` in `aawifi.chan` while the stick is being started; the switch also ends that wait.
- lwIP's sockets apart from the QNX headers (`aw_sock.c`); compiled by AAPlugin's `tools/build/build.py`.

## Changes in 0.2

- Android Auto's RFCOMM channel stays open after the Wi-Fi setup (0.1 closed it after WifiConnectStatus; the phone
  then began the wireless setup again within a second and opened a new TCP connection each time).
- Every refused claim is logged with the reason, and the first request from libcicaa is logged.

## What it does

1. Bluetooth (name "BMW AA"): no screen shows a pairing code, so pairing is "Just Works"; aawifi is therefore
   visible for pairing only during the first 3 minutes after it starts (inquiry scan), then only paired phones
   can connect (`bt/bt_stack.c`, `VISIBLE_MS`). It advertises the Android Auto wireless service (RFCOMM channel 8) and a headset
   record, pages the paired phone and opens its HSP audio gateway, which makes Android start the wireless setup.
2. Sends the phone the Wi-Fi details over RFCOMM (WifiStartRequest / WifiInfoResponse).
3. Runs a 5 GHz access point "BMW AA" (channel 36, WPA2, 192.168.50.1/24, DHCP). The WPA2 passphrase is random (16 characters),
   kept in `aawifi.d` and renewed when a phone pairs; the phone receives it over Bluetooth.
4. Accepts the phone's Android Auto TCP connection on port 5288 (lwIP).
5. Hands the stream to libcicaa through QNX native messages (`src/aw_ipc.h`, MIT): libcicaa claims the
   connection and reads/writes it; aawifi keeps `<pid> <chid> <state> <generation>` in `/dev/shmem/aawifi.chan`.

Started by AAPlugin (from `/mnt/hbdebug/aap/aawifi`) while `/mnt/hbdebug/aap/aawifi.on` exists; exits when the
file is removed. While it holds the dongle, CarPlay wireless cannot use it (io-usb gives the stick to one
program): CarPlay then works by cable only.

Files on the CIC: `/mnt/hbdebug/aap/aawifi.d/` (paired phones, Wi-Fi state), firmware from
`/mnt/hbdebug/aap/fw/` (or CarPlay's `/mnt/hbdebug/cpl/fw/`), log `/mnt/hbdebug/aap/logs/aawifi.log` only while
AA's logging is on (no MAC addresses, keys or phone names are logged).

## Origin

- Bluetooth stack, RTL8821CU USB/Wi-Fi driver, access point (MLME, WPA2), Ethernet/DHCP glue, lwIP port, logging:
  from **bmw-cic-mmi** by wdijahah, https://github.com/wdijahah/bmw-cic-mmi, tag `2026.12.19-pr2`
  (commit 63fe5dd98dd4b8541e465d3bde2a0494231d7f43), directory `cpl/src` – GPL-3.0.
  Changed here: `bt/bt_rfcomm.*` (several channels, outgoing connections), `bt/bt_sdp.*` (Android Auto and
  headset records, SDP client), `bt/bt_stack.*` (Android Auto instead of iAP2/CarPlay), `wireless/cp_wireless.*`
  (texts), `lwip_port/sys_arch.c` (name clash), `cic/cpl_paths.h`, `cic/mbedtls_user_config.h`; CarPlay's mDNS
  and control channel replaced by stubs (`net/aw_stubs.c`). Files marked "aawifi" in their header.
- Android Auto wireless handshake (message ids and fields): after **WirelessAndroidAutoDongle** by Nisarg Jhaveri,
  https://github.com/nisargjhaveri/WirelessAndroidAutoDongle – MIT. No code copied; protocol only.
- lwIP (BSD-3-Clause), commit 77dcd25 as pinned by bmw-cic-mmi; Mbed TLS 3.6 (Apache-2.0).
- Dongle firmware: Realtek, redistributable under `LICENCE.rtlwifi-firmware.txt` (shipped with the package).

`src/aw_main.c`, `src/aw_sock.c`, `src/aw_libc.c`: new for aawifi, GPL-3.0. `src/aw_ipc.h`: MIT, so that
libcicaa (PolyForm Noncommercial) can use the protocol without GPL code.

## Licence

GPL-3.0, see `LICENSE`. Build: `tools/build/build.py` (`build_aawifi`), with QNX Momentics or AAPlugin's open toolchain.
