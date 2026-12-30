# Wireless Android Auto

> [!WARNING]
> Experimental. In its only car test (aawifi 0.1, E9x LCI, C16A) Bluetooth, the Wi-Fi setup and the phone's connection
> worked, but Android Auto did not start. aawifi 0.2 changes that and is not confirmed in a car yet. The cable works as
> before.

**You need** a stick with Wi-Fi **and Bluetooth** on the Realtek **RTL8821CU** chip:

| Stick | |
|---|---|
| TP-Link **Archer T2UB Nano** | The one this was made for |
| TP-Link **Archer T600UB Nano** | Same chip and USB id (`2357:013c`); tested with wireless Android Auto and wireless CarPlay |
| Other RTL8821CU sticks with Bluetooth (`0bda:c820`) | Accepted by the driver, results vary |

Not the T2U Nano (no Bluetooth) and not the TX10UB Nano (another chip).

## First time

1. Install as usual, then remove the install stick and plug in the TP-Link.
2. Start the CIC and wait about a minute.
3. On the phone, open Bluetooth and pair with **BMW AA**. It is visible only for the **first 3 minutes** after aawifi
   starts, and there is no code to compare. Missed it? Restart the CIC.
4. The phone gets the Wi-Fi's name and password by itself. Select **Connect** on the plugin page within the next
   minute, or turn on **Autoconnect**.

Music: with BT Audio (default) it needs the phone's Bluetooth connection to the car as well. If there is no music, try
**AA Audio**.

## Good to know

- A phone on the cable goes first.
- After Exit on the phone, Autoconnect stays off until you select Connect or plug in a cable.
- The stick can only serve one program. For wireless CarPlay, put an empty file `aawifi.off` on the install stick and
  run the installer; remove the file and run it again to switch back.

## It does not connect

Turn on **Logging** and restart the CIC. Try again, then plug in the install stick: `AALOGS/` gets `aawifi.log`,
`cicaa.log` and `plugin.log`.

| `aawifi.log` ends with | Meaning |
|---|---|
| no file | aawifi did not run: see `aawifi` in `plugin.log` and in `AASETTINGS.TXT` |
| `waiting for the TP-Link dongle` | Stick not found: other model, or the port has no power |
| `still in 0bda:1a2b CD-ROM mode` | The stick starts as a CD-ROM and is being switched over: wait up to 2 minutes. If it stays, plug it in again |
| `Wi-Fi/Bluetooth start failed at` | Firmware or stick; it is tried again every 10 s |
| `access point sent` and nothing after | The phone did not join the Wi-Fi (5 GHz, channel 36) |
| `phone connected to Android Auto's port` | Wi-Fi is fine: the rest is in `cicaa.log`, lines with `WIFI` |
