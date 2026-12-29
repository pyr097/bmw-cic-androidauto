"""Unplayable AA voice (no connection / no device) must not keep the voice wanted after the prompt."""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2] / "src/libcicaa"
mic = (root / "aa_mic.h").read_text()
tick = mic[mic.index("#define VOICE_GAP_MS"):mic.index("/* Automatic voice detection")]
wait = mic[mic.index("    while (g_play_run && !voice_may_write()) {"):mic.index("    rpos = g_play_rpos;\n    if (!g_play_run)")]
code = r"""
#include <assert.h>
#include <stdio.h>
#include "aa_aring.h"
typedef void (*aa_log_fn)(const char *, ...);
static aa_log_fn g_mic_lg;
static aring_hdr ring, *g_aring = &ring;
static unsigned now_ms_, g_voice_route_ms, g_mic_hold_until, g_play_rpos, g_last_play_ms;
static int g_speech_want, g_play_run, g_play_alive, g_mic_on, g_mic_cap_run, g_voice_drop, device_ok;
static unsigned long g_mic_sent, g_mic_acks;
static unsigned mic_ms(void) { return now_ms_; }
static void voice_start(void) { if (!g_play_run) { g_play_run = 1; g_play_alive = device_ok; } }
static int passes;
static int voice_may_write(void) { return passes-- <= 0; }
static void usleep_(int us) { (void)us; }
#define usleep usleep_
""" + tick + r"""
static void thread_pass(void) {      /* one pass of the real wait-for-connection loop */
    if (!g_play_alive) return;
    passes = 1;
""" + wait + r"""
}
static int prompt(int drop, int alive) {      /* 1 s prompt, then 5 s of silence: still wanted? */
    int i;
    device_ok = alive; g_voice_drop = drop; ring.active[1] = 1;
    for (i = 0; i < 300; i++) {
        now_ms_ += 20;
        if (i < 50) ring.wpos[1] += 640; else ring.active[1] = 0;
        speech_tick(); thread_pass();
        if (i == 25) assert(g_speech_want == 2);
    }
    return g_speech_want;
}
int main(void) {
    now_ms_ = 100000;
    assert(prompt(0, 1) == 2);       /* connection may still come: the PCM is kept */
    assert(prompt(1, 1) == 0 && !g_play_run);
    assert(prompt(1, 1) == 0);       /* the next prompt starts and ends by itself */
    assert(prompt(0, 0) == 0);       /* playback device did not open */
    puts("PASS voice kept while pending, discarded when unplayable, device failure, next prompt");
    return 0;
}
"""
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp) / "drop.exe"
    subprocess.run(["gcc", "-std=gnu99", "-I", root, "-x", "c", "-", "-o", exe], input=code.encode(), check=True)
    subprocess.run([exe], check=True)

# The session ends (or 0x58 goes) with a prompt still buffered: the thread must end and close FABNavi.
thread = r"""
#include <assert.h>
#include <pthread.h>
#include <stdio.h>
#include <string.h>
#include "aa_aring.h"
typedef void (*aa_log_fn)(const char *, ...);
typedef int snd_pcm_t;
typedef struct { int channel, mode, start_mode, stop_mode; struct { int interleave, format, rate, voices; } format;
    struct { struct { int frag_size, frags_min, frags_max; } block; } buf; } snd_pcm_channel_params_t;
typedef struct { int channel; struct { struct { int frag_size; } block; } buf; } snd_pcm_channel_setup_t;
enum { SND_PCM_OPEN_PLAYBACK, PLUGIN_DISABLE_MMAP, SND_PCM_CHANNEL_PLAYBACK, SND_PCM_MODE_BLOCK, SND_PCM_SFMT_S16_LE,
    SND_PCM_START_DATA, SND_PCM_STOP_STOP };
#define VOICE_DEV 0
static unsigned char mem[ARING_BYTES]; static aring_hdr *g_aring = (aring_hdr *)mem;
#define MIC_RING 8192
static unsigned now_ms_, passes, written; static int opened, stop_at, lose;
static unsigned long long mono_us(void) { return now_ms_ * 1000ULL; }
static int snd_pcm_open(snd_pcm_t **p, int a, int b, int c) { static snd_pcm_t h; (void)a;(void)b;(void)c; *p = &h; ++opened; return 0; }
static void snd_pcm_close(snd_pcm_t *p) { (void)p; --opened; }
#define pcm_drain_close snd_pcm_close
#define snd_pcm_plugin_set_disable(a,b) ((void)0)
#define snd_pcm_plugin_params(a,b) 0
#define snd_pcm_plugin_prepare(a,b) 0
#define snd_pcm_plugin_flush(a,b) ((void)0)
#define snd_pcm_plugin_setup(a,s) ((s)->buf.block.frag_size = 1024)
#define snd_pcm_nonblock_mode(a,b) ((void)0)
#define snd_pcm_file_descriptor(a,b) 0
#define pcm_status(a,b) 0
static void step(void);
static int pcm_write_all(snd_pcm_t *p, int fd, unsigned char *b, int n, int *x, int *r) { (void)p;(void)fd;(void)b;(void)x;(void)r; written += n; step(); return 0; }
#define usleep(us) step()
""" + mic[mic.index("#define VOICE_PREFILL"):mic.index("/* ---------- voice output")] + mic[
    mic.index("static void *voice_thread(void *arg)"):mic.index("static void voice_start(void)")] + r"""
static void step(void) { now_ms_ += 10; assert(++passes < 1000); if (lose && passes == 10) g_voice_conn = 0; if ((int)passes == stop_at) { g_speech_want = 0; g_play_run = 0; } }
static void run(int at, int lose_conn) {
    memset(mem, 0, sizeof mem); g_aring->wpos[1] = 60000; g_aring->active[1] = 1;
    now_ms_ = 100000; passes = written = 0; g_play_rpos = 0; g_voice_route_ms = 0;
    g_voice_conn = 1; g_speech_want = 2; g_play_run = g_play_alive = 1; stop_at = at; g_voice_gate = 1; lose = lose_conn;
    voice_thread(0);
    assert(!opened && !g_play_alive && written && written < 60000 && (int)passes <= at + 1);
}
int main(void) { run(5, 0); run(20, 1); puts("PASS voice thread ends with a prompt still buffered"); return 0; }
"""
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp) / "thread.exe"
    subprocess.run(["gcc", "-std=gnu99", "-I", root, "-x", "c", "-", "-o", exe], input=thread.encode(), check=True)
    subprocess.run([exe], check=True, timeout=30)
