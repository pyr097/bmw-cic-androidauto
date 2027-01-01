# Optional settings

Android Auto works without any of these. The everyday choices are on the
[Settings page](usage.md#the-settings-page); the ones below are small text files.

**To change one:** put the file in the root of the install stick and plug it in, as for an
[installation](install.md#step-2-install-in-the-car). The CIC does not restart; the value is used
the next time Android Auto starts.

**To go back to the default:** remove the file from the stick, or write `default` as its first
word, and plug the stick in again.

> [!IMPORTANT]
> Keep the files you use on the stick. Every time the installer runs, a setting whose file is
> missing goes back to its default.

| File | Content | Default |
|---|---|---|
| `driver.txt` | `right` for right-hand drive | `left` |
| `gps.txt` | `off`: the phone uses its own GPS, not the car's position | on |
| `maxfps.txt` | Pictures per second, `5` to `60` (`0` = no limit) | `25` |
| `video.txt` | `margin_w margin_h [dpi]`, see below | `80 120 140` |
| `keymap.txt` | Lines `cic_key android_key`, for example `12 22` | built-in map |
| `aawifi.off` | Empty file: [wireless Android Auto](wireless.md) off, the TP-Link stick is left alone. The **Wireless** switch on the Settings page does the same, and is kept when you update | wireless on |
| `wifichannel.txt` | `149`: another Wi-Fi channel for [wireless Android Auto](wireless.md), if the phone does not see the network. Only `36` or `149`, and only where it is allowed. Used from the next start of the CIC | `36` |
| `dra300_packs.txt` | Delay of the music with AA Audio | built-in |
| `connector.txt` | Menu connection, for example `0`, `124` or `136` (a change restarts the CIC). Only if the [menu entry is missing](troubleshooting.md#the-android-auto-entry-is-missing) | detected |

**`video.txt`**: the margins leave part of the picture free. A lower dpi makes everything smaller,
so more fits. Margins above `600 320` and a dpi outside `60` to `400` are ignored.

## For tests only

| File | Content |
|---|---|
| `dra300_ms.txt` | Music buffer in ms, `60` to `1000` (default `600`) |
| `vlead_ms.txt` | Video timing experiments, see `live()` in `src/cicaalive/live.inc` |
| `segt.on` | Empty file: DSP transfer tests |
