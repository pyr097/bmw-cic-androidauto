# Using Android Auto

Not installed yet? Start with the [installation guide](install.md).

## The plugin page

**Multimedia → Android Auto** opens it:

![Android Auto page: Connect, AA Audio, Logging, Autoconnect, Settings and the status line](../images/install/plugin-page.svg)

| Entry | What it does |
|---|---|
| **Connect** | Starts Android Auto, or shows it again if it is running |
| **Disconnect** | Ends the session (shown only while one is running) |
| **AA Audio** | Where the music comes from (off by default), see below |
| **Logging** | Off by default. Only needed to [report a problem](troubleshooting.md#reporting-a-problem) |
| **Autoconnect** | Android Auto starts by itself when the CIC has finished loading, the ignition is on and the phone is plugged in or on the Wi-Fi. Off by default; your choice is saved |
| **Settings** | See below |

The last line shows the state of the connection, or the track that is playing (**Now Playing: Nothing** when there is none).

## The Settings page

| Setting | What it does | Default |
|---|---|---|
| **Language** | **Auto** (the CIC's, else English), English, Spanish, Italian, German, French, Dutch, Portuguese, Polish, Russian | Auto |
| **Day/Night** | Android Auto's theme: **Auto (car)** follows the sun at the car's position and uses the car's clock, **Auto (phone)**, **Day** or **Night** | Auto (car) |
| **Volume boost** | Off, +4.5 dB or +9 dB. AA Audio only; +9 dB can distort | Off |
| **30 fps** | 30 pictures a second instead of 25 | Off |
| **Wireless** | The TP-Link stick on or off | On |
| **Now Playing** | Track title on the plugin page | On |
| **Hold voice: back to AA** | Hold the voice button for a second on a BMW screen to return. A short press still starts BMW voice control, when you let go | On |
| **Hold MENU: BMW menu** | Tap: AA home. Hold: BMW main menu | On |
| **Calls: stay in AA** | Android Auto stays on screen when a call opens the CIC's telephone page. To open that page yourself, leave with **MENU** held first | Off |

Some choices apply at the next **Connect**; the page then says so. AA Audio always uses the
better resampler, which has no switch.

## Music: AA Audio or BT Audio

| **AA Audio** | Music plays | Use it when |
|---|---|---|
| on | with Android Auto, over the cable or Wi-Fi | you want everything through Android Auto, including cars without Bluetooth A2DP |
| off (BT Audio, default) | over the car's Bluetooth | the phone is already paired for music and the car supports A2DP |

Navigation voice and the Assistant use the CIC's navigation voice output. On Asian CICs
(Japan, Korea, China) they are mixed into the music with AA Audio, and go over Bluetooth with
BT Audio. In BT Audio, system sounds are not played.

Changing it ends the running session: select **Connect** again. Phone calls always use the
car's Bluetooth, so keep the phone paired.

## Buttons while Android Auto is on screen

| Button | Action |
|---|---|
| iDrive: turn, push, 4 directions | Move and select |
| **BACK** | Back |
| **MENU** | Android Auto home; held: BMW main menu |
| **NAV** | Maps |
| **MEDIA** (CD) | Media |
| **TEL** | Phone |
| **OPTION** | Back to the plugin page |
| **RADIO** | The car's radio, as always |
| Steering wheel: voice button | Google Assistant |
| Steering wheel: skip keys, F-series scroll wheel | Previous / next track (with AA Audio) |

Some CIC versions do not allow every button to be taken over: those keep their normal function.

## Leaving and coming back

Press **OPTION** or **RADIO**, or use the exit icon in Android Auto. This only hides the picture:
the session keeps running. **Connect** brings it back at once. After a phone call Android Auto
comes back by itself.

## Phone calls

Calls use the car's own Bluetooth, by cable and by Wi-Fi: keep the phone paired with the car. With **Calls: stay in AA**
on, you see and end them on Android Auto's screen. With **AA Audio** on, the car's entry in the phone's Bluetooth settings
needs only **calls**, not media audio.

In reverse gear or with PDC, Android Auto steps aside and comes back by itself.
