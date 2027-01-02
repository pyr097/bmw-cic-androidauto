# AAPlugin: Android Auto for BMW CIC HIGH

> **This version is made and maintained by [pyr097](https://github.com/pyr097), with Claude.** It is based on the original
> [AAPlugin by josemalm32](https://github.com/josemalm32/bmw-cic-androidauto).

Android Auto, **by cable or Wi-Fi**, on the factory screen of a BMW with a **CIC HIGH** head unit. No new screen and no
extra box: it is a plugin that runs on the CIC itself and works with the iDrive controller, the steering-wheel buttons,
the speakers and the car's microphone.

Current version: `1.1.4-rc8-wifi11`. This is a community fork, not an official release.

> [!WARNING]
> **Use at your own risk.** Keep an uninstaller stick at hand.

> [!TIP]
> **Recommended way to install:** [BMW CIC USB Suite](https://github.com/pyr097/bmw-cic-usb-suite), a Windows app that makes the USB stick for you. [How](#recommended-bmw-cic-usb-suite)

**More for the same screen:** live engine data, fault codes and xDrive control, in [more plugins for your CIC](#more-plugins-for-your-cic).

## How it looks

The plugin adds its pages to the CIC's own menu. Open **CD/Multimedia → Android Auto**:

![CD/Multimedia menu with the Android Auto entry selected](docs/images/pages/menu.png)

| Android Auto | Settings |
|---|---|
| ![Android Auto page: Connect, Disconnect, Settings and the current track](docs/images/pages/main.png) | ![Settings page: Autoconnect, Wireless, Sound, Display, Buttons and calls, Logging and the version](docs/images/pages/settings.png) |
| **Sound** | **Display** |
| ![Sound page: AA Audio and Volume boost](docs/images/pages/sound.png) | ![Display page: Language, Day/Night, 30 fps and Now Playing](docs/images/pages/display.png) |
| **Buttons and calls** | **Language** |
| ![Buttons and calls page: Hold voice, Hold MENU and Calls: stay in AA](docs/images/pages/buttons.png) | ![Language page: Auto, English, Español, Italiano, Deutsch, Français, Nederlands and more](docs/images/pages/language.png) |

Drawings, not photos. The look differs a little between CIC versions.

## Who made what

| Who | What this fork has from them |
|---|---|
| [pyr097](https://github.com/pyr097), with Claude | This version: joins the forks below, adds the features listed under [What is different](#what-is-different-in-this-fork), builds and tests it in the car, makes the releases |
| [josemalm32](https://github.com/josemalm32/bmw-cic-androidauto) | The original project: AAPlugin itself, up to 1.1.4-rc8 |
| [dertechnikfrea (mclovin)](https://github.com/dertechnikfrea) | The prebuilt Wi-Fi package (1.1.3 based) that wireless support and the reused video decoder come from. Also microphone, voice and autoconnect work in the original |
| [fcischele](https://github.com/fcischele/bmw-cic-androidauto) | Stability fixes, Docker build, emulator, tests, project layout |
| [mjoliver](https://github.com/mjoliver/bmw-cic-androidauto) | The better AA Audio resampler |
| [wdijahah and bmw-cic-mmi](https://github.com/wdijahah/bmw-cic-mmi) | Video decoder base, display route, many CIC techniques, and the base of `aawifi` |
| [VelvetyWhite (Emilian Covrig)](https://github.com/VelvetyWhite/bmw-cic-androidauto) | Notes on wireless Android Auto: the phone's pings, call sound, a clean stop of the Bluetooth side |
| [zedspeirs-main](https://github.com/zedspeirs-main/bmw-cic-mmi) | Limit on nested Bluetooth service replies, sending only the newest GPS position |
| [Pandza](https://github.com/Pandza) | Android Auto stays on screen during a call |
| [MajSzymon](https://github.com/MajSzymon) | USB safety fixes: a hanging USB program, too large video messages |
| [frvnzz](https://github.com/frvnzz/bmw-cic-mmi) | The Wi-Fi channel setting, the log line fix |
| [Wozzify](https://github.com/Wozzify/EWESB-Coder-Cic) | EWESB Coder, for coding the CIC over USB |

Many more people contributed code, translations and car tests: see [CREDITS.md](CREDITS.md).

## What is different in this fork

Compared with the official 1.1.4-rc8:

**Added**
- **Wireless Android Auto** with a TP-Link Archer T2UB Nano or T600UB Nano ([guide](docs/guide/wireless.md))
- **Settings page** on the CIC: language, Day/Night, volume boost, 30 fps, wireless, now playing, held buttons, calls
- **Language choice:** Auto (follows the CIC), English, Spanish, Italian, German, French, Dutch, Portuguese, Polish, Russian
- **Now playing:** the track title on the plugin page
- **Hold MENU** for the BMW main menu; **hold the voice button** to return to Android Auto
- **Calls: stay in AA:** Android Auto stays on screen during a call (optional)
- **Better sound** with AA Audio, and music returns sooner after a voice prompt
- **Full uninstaller** that also deletes the logs

**More robust**
- A stopped music writer is restarted
- Another USB device no longer hides the phone
- Autoconnect does not stay off silently
- The uninstaller keeps any log it could not copy

Full list: [CHANGELOG.md](CHANGELOG.md).

## What you get

| | |
|---|---|
| **Video** | H.264 decoded by the CIC's own DSP, 720p, 25 fps (30 optional) |
| **Audio** | Music, navigation and Assistant through the car speakers |
| **Microphone** | Google Assistant, voice search and replies |
| **Controls** | iDrive rotary and buttons, steering-wheel voice and skip keys |
| **Car** | Steps aside for reverse camera and PDC, sends the car's GPS position, day and night theme |
| **Convenience** | Autoconnect, automatic recovery of broken sessions |

Phone calls use the car's Bluetooth, as usual: keep the phone paired with the car, also with wireless Android Auto.

## Compatibility

**CIC HIGH only.** NBT, NBT EVO, CIC MID and CCC are not supported.

This version is tested in a **BMW E92 330d from 2010**. The official project has been confirmed on these.

| CIC software | Cars confirmed by the official project |
|---|---|
| 9283417A (B1107-501-1123L) | E81, E82, E90, E91, E92, E93 |
| B1107-501-1121A | E60, E61, E70, E71 |
| B1107-501-1123S | F07, F25, F30 |
| B1107-501-1123B | F10, F11 |
| B1103-500-1048A, B1009-500-1019C, B1003-500-0947B | E9x LCI |

More CIC versions are supported. [Find your CIC version](docs/guide/cic-version.md).

## More plugins for your CIC

Your CIC can do more than Android Auto. These plugins run on the original screen too, with the iDrive controller, and need no phone.
They are my versions of the originals by [josemalm32](https://github.com/josemalm32):

| [Live Monitor](https://github.com/pyr097/cic-live-monitor): live engine data | [Live Monitor](https://github.com/pyr097/cic-live-monitor): fault codes |
| --- | --- |
| [![Live Monitor: power and torque gauges](https://raw.githubusercontent.com/pyr097/cic-live-monitor/main/docs/images/drive-gauges.png)](https://github.com/pyr097/cic-live-monitor) | [![Live Monitor: fault codes of the engine](https://raw.githubusercontent.com/pyr097/cic-live-monitor/main/docs/images/faults-list.png)](https://github.com/pyr097/cic-live-monitor#fault-codes) |
| **[Live Monitor](https://github.com/pyr097/cic-live-monitor): particulate filter** | **[xDrive](https://github.com/pyr097/cic-xdrive): switch it off and on** |
| [![Live Monitor: particulate filter](https://raw.githubusercontent.com/pyr097/cic-live-monitor/main/docs/images/dpf.png)](https://github.com/pyr097/cic-live-monitor#dpf-history) | [![xDrive: main page](https://raw.githubusercontent.com/pyr097/cic-xdrive/main/docs/images/main.png)](https://github.com/pyr097/cic-xdrive) |

- **[Live Monitor](https://github.com/pyr097/cic-live-monitor)** shows power, torque, boost, temperatures and the particulate filter live, warns you with pop-ups,
  and reads and clears the fault codes of the car. You can also [design your own screens](https://pyr097.github.io/cic-live-monitor/editor.html).
- **[xDrive](https://github.com/pyr097/cic-xdrive)** switches xDrive off and on, watches the transfer case and clears DSC faults. Read its warnings first: it
  changes a safety system, not every car can be switched, and the switching has not yet been confirmed on a car.
- **[CFW](https://github.com/pyr097/cic-plugin-framework)** is what both run on. It adds an app manager to **Settings** on the CIC. Install it first, or
  put it on the same stick with them.

CFW and its plugins need a stick of their own: do not mix them with the files of Android Auto.
**[USB Suite](https://github.com/pyr097/bmw-cic-usb-suite)**, a Windows app, makes the stick for any of these projects, always with the latest versions.

*Pictures rendered on a PC.*

## Install

The CIC must have `REMOTE_HMI` coded as `aktiv`. Details: [installation guide](docs/guide/install.md).

### Recommended: BMW CIC USB Suite

[BMW CIC USB Suite](https://github.com/pyr097/bmw-cic-usb-suite) is a free app for Windows 10 and 11 that makes the stick for you, always with the latest
version. Nothing to extract, and nothing to install on the PC.

[![USB Suite: Android Auto](https://raw.githubusercontent.com/pyr097/bmw-cic-usb-suite/main/docs/images/android-auto.png)](https://github.com/pyr097/bmw-cic-usb-suite)

1. **[Download BMW-CIC-USB-Suite.exe](https://github.com/pyr097/bmw-cic-usb-suite/releases/latest/download/BMW-CIC-USB-Suite.exe)** and open it. If Windows says it protected your PC, press
   **More info > Run anyway**: the app is not signed.
2. Choose **Android Auto**.
3. Insert a USB stick, tick the red box and press **Erase and make stick**. **Everything on the stick is erased.**
4. With the CIC fully started, plug in the stick and wait until the CIC restarts by itself. Then unplug it, plug in your phone, and open
   **Multimedia → Android Auto**.

To remove it, make a stick in the **Uninstall** tab of the app. It offers both uninstallers below.

### By hand, with the ZIP

**Download the zips from the [latest release](https://github.com/pyr097/bmw-cic-androidauto/releases/latest)**, or [build them yourself](#building). Do not use the green
**Code → Download ZIP** button: that is the source code.

1. Extract `AAPlugin-<version>.zip` to the root of an empty FAT32 USB stick.
2. Start the car and wait until the CIC has **fully started**.
3. Plug in the stick and wait until the CIC restarts by itself.
4. Unplug the stick, plug in your phone, and open **Multimedia → Android Auto**.

**Remove it** with one of these sticks:

| Zip | Logs |
|---|---|
| `AAPlugin-Uninstaller-<version>.zip` | Copied to the stick |
| `AAPlugin-Full-Uninstaller-<version>.zip` | **Deleted** |

If [CarPlay](https://github.com/pyr097/bmw-cic-mmi) is installed too, it stays on the CIC. Installing it again afterwards is
**recommended, but not required**.

## Building

You need QNX Momentics 6.3.x and Python 3.8+. The video decoder runs on a separate chip, so choose one:

- **Full build:** also install TI C6000 tools 7.4.24 and Git for Windows, and set `C6X_ROOT`.
- **Without TI's tools:** set `PREBUILT_DSP_ZIP` to an installer zip from the
  [releases](https://github.com/pyr097/bmw-cic-androidauto/releases), and its decoder is reused.

In Windows PowerShell:

```powershell
$env:C6X_ROOT = "C:\c6000_7.4.24"
python tools\build\build.py
python tools\build\build_uninstaller.py
python tools\build\build_uninstaller.py --full
```

The zips are written to `builds\`. More: [building from source](docs/guide/building.md).

## Guides

[Using Android Auto](docs/guide/usage.md) · [Wireless](docs/guide/wireless.md) ·
[Troubleshooting](docs/guide/troubleshooting.md) · [Optional settings](docs/guide/settings.md) ·
[Add support for your car](docs/guide/new-car.md) · [Developer docs](docs/README.md)

## License

[PolyForm Noncommercial 1.0.0](LICENSE.md): free for noncommercial use. Selling it, or including it in a paid product or
service, needs written permission from josemalm32. See [NOTICE.md](NOTICE.md). `aawifi` is a separate GPL-3.0 program;
its source is in `third_party/aawifi`.

Not affiliated with BMW or Google. Never operate the screen while driving.
