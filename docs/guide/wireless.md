# Wireless Android Auto

> [!NOTE]
> Experimental. The cable always works too, and a phone on the cable goes first.

**You need** a USB stick with Wi-Fi **and Bluetooth** on the Realtek **RTL8821CU** chip:

| Stick | |
|---|---|
| TP-Link **Archer T2UB Nano** | The one this was made for |
| TP-Link **Archer T600UB Nano** | Same chip and USB id (`2357:013c`); tested with wireless Android Auto and wireless CarPlay |
| Other RTL8821CU sticks with Bluetooth (such as `0bda:c820`) | Accepted by the driver, results vary |

Not the T2U Nano (no Bluetooth) and not the TX10UB Nano (another chip). The phone needs 5 GHz Wi-Fi.

## First time

1. Install as usual, then remove the install stick and plug the Wi-Fi stick into the car's USB port.
2. Restart the CIC and wait about a minute. **Wireless** in **Settings** must be on; it is after installing.
3. On the phone, open Bluetooth and pair with **BMW AA**. There is no code to compare. It is visible only for the
   **first 3 minutes**. Missed it? Switch **Wireless** off, wait 10 seconds and switch it on again: **BMW AA** is
   back within about a minute.
4. The phone gets the Wi-Fi's name and password by itself. Select **Connect** on the plugin page within the next
   minute, or turn on **Autoconnect**.

If the page shows `Starting Wi-Fi stick`, give it up to 2½ minutes. Some sticks start as a CD-ROM and are switched over
first. This time does not count against Connect.

Music: with **AA Audio** off (default) it needs the phone's Bluetooth connection to the car as well. If there is no
music, turn on **Settings → Sound → AA Audio**.

## Phone calls

Keep the phone paired with the car's own Bluetooth as well as with **BMW AA**. It stays connected to both: the car's is for
calls, **BMW AA** starts Android Auto. Leave calls **on** for both in the phone's Bluetooth settings: without it
**BMW AA** cannot start Android Auto. About 10 seconds after Android Auto has started, **BMW AA** gives up its part in
calls, so they go to the car. If a call is not on the car's speakers, choose the car on the phone's call screen.

With **AA Audio** on, media audio can be off in the phone's settings for the car; leave calls on.

## With Autoconnect

Your choice, on or off, is saved: it stays after a restart and after an update, until you change it.

Once paired, the CIC calls the phone by itself after every start. Android Auto opens when the CIC has finished loading,
the ignition is on and the phone has joined the Wi-Fi.

While it is on, some things only pause it. The switch itself stays on:

| What happens | Android Auto opens again |
|---|---|
| The connection drops | By itself |
| You end it on the phone (Exit) | After **Connect**, a cable or a CIC restart |
| You select **Disconnect** | After **Connect**, or a CIC restart |

## Good to know

- The stick can serve only one program at a time. To use it for wireless CarPlay, switch **Wireless** off in
  **Settings**, and on again to come back. Installing an update keeps your choice.
- An empty file `aawifi.off` on the install stick does the same during an installation.

## It does not connect

Turn on **Logging** (in **Settings**) and restart the CIC. Try again, then plug in the install stick: `AALOGS/` gets `aawifi.log`,
`cicaa.log` and `plugin.log`.

Look for the last of these lines in `aawifi.log`:

| Line | Meaning |
|---|---|
| no file | The Wi-Fi program did not run: is **Wireless** on? See `aawifi` in `plugin.log` and in `AASETTINGS.TXT` |
| `waiting for the TP-Link dongle (the CIC's USB ...` | Normal for about the first minute after a start |
| `waiting for the TP-Link dongle (USB works, no device on it)` | The port has no power, or the CIC lost the stick: plug it in again |
| `waiting for the TP-Link dongle (USB works, other devices: ...)` | The stick is another model, or the CIC lost it: plug it in again |
| `dongle not opened (no Bluetooth ...` | The stick's Bluetooth was busy; it is tried again every 10 s |
| `still in 0bda:1a2b CD-ROM mode` | The stick starts as a CD-ROM and is being switched over: wait up to 2 minutes. If it stays, plug it in again |
| `Wi-Fi/Bluetooth start failed at` | Firmware or stick; it is tried again every 10 s |
| `access point sent`, but the phone never joins the Wi-Fi | The phone may not see the channel: try [`wifichannel.txt`](settings.md) with `149` |
| `ready: Wi-Fi ok, Bluetooth ok` and nothing after | No phone came: check that it is paired with **BMW AA** |
| `access point sent` and nothing after | The phone did not join the Wi-Fi (5 GHz, channel 36) |
| `WPA2 M1 not answered` or `WPA2 M3 not answered` | The phone is slow to sign in to the Wi-Fi: it is asked again, four times in all |
| `not answered -> deauthenticating` | The phone never answered and was sent away. Remove **BMW AA** from the phone's Bluetooth and pair again |
| `STA sent Deauth` or `STA sent Disassoc` | The phone left the Wi-Fi by itself; the line says why |
| `has not opened Android Auto` | The phone is on the Wi-Fi but Android Auto did not start on it: unlock it and press **Connect** |
| `phone connected to Android Auto's port` | Wi-Fi is fine: the rest is in `cicaa.log`, lines with `WIFI` |
