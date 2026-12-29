"""Music resampler (clock drift) and the Settings page's volume boost, on the code of aadsp.c."""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2] / "src"
dsp = (root / "aadsp/aadsp.c").read_text()
media = dsp[dsp.index("static struct {\n    unsigned target"):dsp.index("/* Car test:", dsp.index("static struct {\n    unsigned target"))]
macros = "\n".join(line for line in dsp.splitlines()
                   if line.startswith(("#define TRIM_SETTLE_MS", "#define EMA_SHIFT", "#define FADE_FRAMES")))
code = r"""
#include <assert.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <fcntl.h>
#include <unistd.h>
#include "aa_aring.h"
#define AAP_BOOST_LVL "boost.lvl"
#define RATE 48000u
#define PF 504u
#define RING_FRAMES (ARING_CH / 4u)
#define lg(...) ((void)0)
""" + macros + r"""
static unsigned nowms;
static unsigned now_ms(void) { return nowms; }
static unsigned char store[ARING_BYTES];
static aring_hdr *g_ring = (aring_hdr *)store;
static unsigned g_rpos, g_gen;
static void ring_attach(void) { g_rpos = g_ring->wpos[0]; g_gen = g_ring->gen[0]; }
""" + media + r"""
static unsigned written;
static void feed(unsigned frames) {            /* 1 kHz sine, amplitude 10000 */
    uint8_t *d = aring_data(g_ring, 0);
    while (frames--) {
        short s[2]; s[0] = s[1] = (short)lrint(10000.0 * sin(2 * M_PI * 1000.0 * written / RATE));
        memcpy(d + ((written * 4u) & (ARING_CH - 1)), s, 4);
        written++;
    }
    g_ring->wpos[0] = written * 4u;
}
/* phone clock off by ppm: the level stays near the target and the sine has no jumps */
static void run(int ppm) {
    short out[PF * 2], last = 0; double owe = 0; unsigned n, i, packs = 48000u * 600u / PF, level;
    memset(&F, 0, sizeof F); written = 0;
    F.target = ms_fr(200); F.burst = ms_fr(100); F.band = ms_fr(15); F.over = ms_fr(300);
    g_ring->active[0] = 1; g_ring->codec0 = 1; g_ring->gen[0] = g_gen = 1; g_ring->wpos[0] = 0; g_rpos = 0;
    feed(F.target + 64);
    for (n = 0; n < packs; n++) {
        media_take(out);
        if (n > 100) for (i = 0; i < PF; i++) {
            /* largest step of this sine: 10000 * 2 pi * 1000 / 48000 = 1309 */
            assert(abs(out[2 * i] - last) < 1500); assert(out[2 * i] == out[2 * i + 1]); last = out[2 * i];
        } else last = out[2 * (PF - 1)];
        owe += PF * (1.0 + ppm * 1e-6); i = (unsigned)owe; owe -= i; feed(i);
        level_sample();
        nowms += 10;
    }
    level = (g_ring->wpos[0] - g_rpos) / 4u;
    assert(!F.under && !F.trims);
    assert(level > F.target - ms_fr(60) && level < F.target + ms_fr(60));
    printf("  %+d ppm: level %u ms, drift -%lu/+%lu\n", ppm, fr_ms(level), F.drops, F.inserts);
}
int main(void) {
    short out[PF * 2];
    rs_init();
    run(0); run(300); run(-300); run(1200); run(-1200);
    unlink(AAP_BOOST_LVL); assert(boost_load() == 4096);
    FILE *f = fopen(AAP_BOOST_LVL, "w"); fputs("1\n", f); fclose(f); assert(boost_load() == 6881);
    f = fopen(AAP_BOOST_LVL, "w"); fputs("2\n", f); fclose(f); g_boost_q12 = boost_load(); assert(g_boost_q12 == 11544);
    for (unsigned i = 0; i < 2 * PF; i++) out[i] = i & 1 ? -20000 : 1000;
    media_gain(out);
    assert(out[0] == 2818 && out[1] == -32768);        /* +9 dB, clipped at full scale */
    unlink(AAP_BOOST_LVL);
    puts("PASS resampler follows the phone's clock; volume boost");
    return 0;
}
"""
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp) / "rs.exe"
    subprocess.run(["gcc", "-std=gnu99", "-D_GNU_SOURCE", "-O2", "-I", str(root / "libcicaa"), "-x", "c", "-", "-o", exe, "-lm"],
                   input=("#include <stdlib.h>\n" + code).encode(), check=True)
    subprocess.run([exe], check=True, cwd=tmp)
