"""The access point's WPA2 sign-in (third_party/aawifi/src/wireless) with a phone that loses messages: an unanswered one is
sent again after a second, four times in all, then the phone is sent away; and nested Bluetooth service answers end."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[2]
src = root / "third_party/aawifi/src"
mbed = Path(os.environ.get("MBEDTLS_DIR", root / "third_party/mbedtls"))
if not (mbed / "library/aes.c").exists():
    print("SKIP: needs the mbed TLS sources (MBEDTLS_DIR)")
    sys.exit(0)
code = r"""
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "wireless/ap_mlme.h"
#include "bt/bt_sdp.h"
static struct ap_mlme ap; static const uint8_t BSS[6] = {2,0,0,0,0,1}, STA[6] = {4,0,0,0,0,9};
static uint8_t pmk[32], ptk[WPA2_PTK_LEN], last[600]; static size_t last_n; static int sent, deauth, reason, ok, gone; static uint64_t now = 5000;
static int tx(void *u, const struct rtl8821c_tx_meta *m, const uint8_t *f, size_t n) { (void)u; (void)m;
    if (f[0] == 0xc0) { deauth++; reason = f[24]; } else if (n > 32 && f[30] == 0x88 && f[31] == 0x8e) { sent++; last_n = n - 32; memcpy(last, f + 32, last_n); } return 0; }
static void auth(void *u, const uint8_t *m) { (void)u; (void)m; ok++; } static void left(void *u, const uint8_t *m, int why) { (void)u; (void)m; gone = why; }
static void join(void) { uint8_t f[40] = {0}; memcpy(f + 4, BSS, 6); memcpy(f + 10, STA, 6); memcpy(f + 16, BSS, 6); sent = deauth = ok = 0; gone = -1; ap_mlme_rx_80211(&ap, f, 28, 0, now); }
static void from_phone(const uint8_t *e, size_t n) { uint8_t f[400] = {0}; static const uint8_t llc[8] = {0xaa,0xaa,3,0,0,0,0x88,0x8e}; struct rtl8821c_rx_info ri; static int sc;
    f[0] = 0x08; f[1] = 1; memcpy(f + 4, BSS, 6); memcpy(f + 10, STA, 6); memcpy(f + 16, BSS, 6); f[22] = ++sc << 4; memcpy(f + 24, llc, 8); memcpy(f + 32, e, n); memset(&ri, 0, sizeof ri); ap_mlme_rx_80211(&ap, f, 32 + n, &ri, now); }
/* the answer to the message m (M1 -> M2 with the phone's nonce, M3 -> M4): its replay counter, our key's MIC */
static void answer(const uint8_t *m, int which) { uint8_t e[99] = {0}, mic[16], sn[32]; memset(sn, 7, 32); e[0] = 2; e[1] = 3; e[3] = 95; e[4] = 2; e[5] = which == 2 ? 1 : 3; e[6] = 0x0a; memcpy(e + 9, m + 9, 8);
    if (which == 2) { memcpy(e + 17, sn, 32); assert(!ap_wpa2_derive_ptk(pmk, BSS, STA, m + 17, sn, ptk)); }
    assert(!ap_wpa2_eapol_mic(ptk, e, 99, mic)); memcpy(e + 81, mic, 16); from_phone(e, 99); }
static void run(int ms) { int i; for (i = 0; i < ms; i += 500) { now += 500; ap_mlme_tick(&ap, now); } }
int main(void) {
    struct ap_mlme_cfg c; struct ap_mlme_ops o; uint8_t m1[600]; int lose1, lose3, i;
    memset(&c, 0, sizeof c); memset(&o, 0, sizeof o); memset(pmk, 3, 32); memcpy(c.bssid, BSS, 6); memcpy(c.pmk, pmk, 32); c.channel = 36; c.bw_mhz = 40;
    o.tx_80211 = tx; o.on_sta_authorized = auth; o.on_sta_disconnected = left; ap_mlme_init(&ap, &c, &o);
    /* nothing lost: one of each, and none after it */
    join(); assert(sent == 1); answer(last, 2); assert(sent == 2); answer(last, 4); assert(ok == 1 && ap.sta_authorized); run(5000); assert(sent == 2 && !deauth);
    /* 0..3 of each message lost: the phone still gets in */
    for (lose1 = 0; lose1 < 4; ++lose1) for (lose3 = 0; lose3 < 4; ++lose3) {
        join(); for (i = 0; i < lose1; ++i) run(1000); assert(sent == 1 + lose1); answer(last, 2);
        for (i = 0; i < lose3; ++i) run(1000); assert(sent == 2 + lose1 + lose3); answer(last, 4); assert(ok == 1 && !deauth && ap.sta_authorized); }
    /* a late answer to the first send counts, one to another sign-in does not */
    join(); memcpy(m1, last, sizeof m1); run(2000); assert(sent == 3); answer(m1, 2); assert(sent == 4); answer(last, 4); assert(ok == 1);
    join(); answer(m1, 2); assert(sent == 1 && !ok);
    /* never answered: sent four times, then sent away (reason 15), and it can sign in again */
    run(3000); assert(sent == 4 && !deauth); run(1000); assert(deauth == 1 && reason == 15 && gone == AP_STA_GONE_HANDSHAKE && !ap.sta_assoc); run(5000); assert(sent == 4 && deauth == 1);
    join(); answer(last, 2); answer(last, 4); assert(ok == 1); ap_mlme_free(&ap);
    {   /* SDP: a real answer is found, one nested too deep is refused */
        uint8_t r[400]; int d, n; for (d = 1; d <= 40; d += 1) { static const uint8_t ch[7] = {0x35, 5, 0x19, 0, 3, 8, 5}; uint8_t body[200]; int k, len = 7;
            memcpy(body + 100, ch, 7); for (k = 1, n = 100; k < d; ++k) { n -= 2; body[n] = 0x35; body[n + 1] = len; len += 2; }
            r[0] = 7; r[1] = 0; r[2] = 1; r[3] = 0; r[4] = len + 3; r[5] = 0; r[6] = len; memcpy(r + 7, body + n, len); r[7 + len] = 0; k = bt_sdp_client_parse_rfcomm_ch(r, 8 + len);
            assert(d <= 4 ? k == 5 : d > 10 ? k <= 0 : 1); } }
    puts("PASS aawifi: WPA2 sign-in survives lost messages, ends cleanly without answers; nested SDP answers are refused");
    return 0;
}
"""
with tempfile.TemporaryDirectory() as tmp:
    d = Path(tmp)
    (d / "t.c").write_text(code)
    subprocess.run(["gcc", "-std=gnu99", "-g", "-w", "-D_GNU_SOURCE", "-fsanitize=address,undefined", "-I", str(src), "-I", str(src / "common"),
                    "-I", str(src / "wireless"), "-I", str(src / "bt"), "-I", str(mbed / "include"), "-I", str(mbed / "library"), str(d / "t.c"),
                    str(src / "wireless/ap_mlme.c"), str(src / "wireless/ap_wpa2.c"), str(src / "bt/bt_sdp.c"), str(src / "common/cp_log.c"),
                    *map(str, sorted((mbed / "library").glob("*.c"))), "-o", str(d / "t")], check=True)
    r = subprocess.run([str(d / "t")], capture_output=True, text=True)
    print(r.stdout.splitlines()[-1] if r.stdout else "", r.stderr[-1500:] if r.returncode else "")
    raise SystemExit(r.returncode)
