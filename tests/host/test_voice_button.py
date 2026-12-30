"""Steering-wheel voice button: AA shown -> Assistant only; AA hidden -> tap is BMW's, held brings AA back and BMW never
hears of it. The real hook, aux_tick's and aux_thread's parts, with the CIC's handler and its 3 proxy instances faked."""
from pathlib import Path
import subprocess
import tempfile

s = (Path(__file__).resolve().parents[2] / "src/plugin/AAPlugin.cpp").read_text(encoding="utf-8")
part = lambda a, b: s[s.index(a):s.index(b, s.index(a))]
held = part("            const unsigned long vd = g_voice_down_ms;", "        }\n        iba_queue(")
tick = part("    if (g_ptt_release_ms && ", "    if (g_resume_want) resume_hidden_aa();")

code = r"""
#include <cassert>
#include <cstring>
#include <string>
#define AAP_HOLDVOICE_OFF "x"
#define VOICE_HOLD_MS 1000UL
#define PTT_TAP_MS 120UL
enum { CICAA_IN_KEY = 1, TASK_AUX = 2 };
typedef int (*MsgHandler)(void*, void*); typedef void (*PttValid)(void*, int); typedef int (*PttDecode)(void*, void*, int); typedef void (*PttNotify)(void*, void*);
static unsigned long g_ptt_orig, g_ptt_valid, g_ptt_dec, g_ptt_notify, g_ptt_at, now = 5000;
static int g_aa_polling = 1, g_live_disp, g_cam_view, off, g_iba_tid = 1, tid = 1, busy = 1;
static volatile int g_resume_want, g_ptt_state, g_ptt_taken; static volatile unsigned long g_voice_down_ms, g_ptt_release_ms;
static int pthread_self() { return tid; } static long mono_ms() { return now; } static bool file_exists(const char*) { return off; }
static void alog(const char*) {} static void alog_val(const char*, int) {} static void iba_queue(int) {}
static std::string bmw, google;
static int aa_busy() { return busy; } static int input(int, int code, int down) { assert(code == 84); google += down ? 'D' : 'U'; return 0; }
static int (*g_aa_busy)() = aa_busy, (*g_aa_input)(int, int, int) = input, (*g_aa_speech_want)() = 0;
struct Msg { char pad[8]; unsigned char op; int v; }; static char proxy[3][600];
static int valid_now[3];
static int idx(void* p) { return ((char*)p - proxy[0]) / 600; }
static void valid(void* p, int on) { valid_now[idx(p)] = on; }
static int decode(void* m, void* d, int n) { assert(n == 3); if (((Msg*)m)->v < 0) return 0; memcpy(d, &((Msg*)m)->v, 4); return 1; }
static int lists;
static void notify(void* list, void* p) { int off_ = (char*)list - (char*)p; assert(valid_now[idx(p)] == 1 && off_ == (lists++ & 1 ? 0x70 : 0x50));
    if (off_ == 0x50 && idx(p) == 0) bmw += *(int*)((char*)p + 124) ? 'D' : 'U'; }
static int original(void* p, void* m) { if (((Msg*)m)->op != 12) { bmw += '?'; return 1; } valid(p, 0); if (!decode(m, (char*)p + 124, 3)) return 0; valid(p, 1); notify((char*)p + 0x50, p); notify((char*)p + 0x70, p); return 1; }
""" + part("enum { PTT_IDLE = 0", "static void ptt_install(void* self) {") + r"""
static void aux(unsigned long ms) {                       /* aux_thread's 100 ms steps, aux_tick after each */
    for (unsigned long end = now + ms; now < end;) { now += 100; const unsigned long t_now = now; const int d = g_live_disp;
""" + held + tick + r"""
        if (g_resume_want) { g_resume_want = 0; g_live_disp = 1; g_ptt_state = 0; } }
}
static void msg(int v, int op = 12) { for (int i = 0; i < 3; ++i) { Msg m; m.op = op; m.v = v; assert(ptt_hook(proxy[i], &m) == (v >= 0)); } }
static void start(int shown) { assert(!ptt_any(PTT_KEPT) && !ptt_any(PTT_RELEASE) && !g_ptt_release_ms); g_live_disp = shown; g_ptt_state = 0; bmw = google = ""; lists = 0; }
int main() {
    g_ptt_orig = (unsigned long)original; g_ptt_valid = (unsigned long)valid; g_ptt_dec = (unsigned long)decode; g_ptt_notify = (unsigned long)notify;
    start(1); msg(1); aux(300); msg(0); assert(google == "DU" && bmw == "");                       /* on screen: Google only */
    start(1); msg(1); aux(3000); msg(1); msg(0); assert(google == "DU" && bmw == "");
    start(0); msg(1); aux(300); assert(bmw == ""); msg(0); assert(bmw == "D"); aux(300); assert(bmw == "DU" && google == "" && !g_live_disp);   /* tap */
    assert(lists == 12);                                                                           /* 3 instances, 2 lists, press + release */
    start(0); msg(1); aux(900); assert(!g_live_disp); aux(200); assert(g_live_disp); msg(1); msg(0); aux(300); assert(bmw == "" && google == "");  /* held */
    msg(1); msg(0); assert(google == "DU" && bmw == "");                                           /* the next press is the Assistant's */
    start(0); msg(1); now += 1050; msg(0); aux(100); assert(g_live_disp && bmw == "");             /* aux_thread was late */
    start(0); msg(1); msg(0); msg(1); assert(bmw == "DU"); msg(0); aux(300); assert(bmw == "DUDU"); /* two quick taps */
    start(0); msg(1); aux(200); g_live_disp = 1; msg(0); aux(200); assert(bmw == "" && google == "");  /* AA came back by itself meanwhile */
    start(0); msg(1); aux(200); g_aa_polling = 0; msg(0); aux(300); assert(bmw == "DU"); g_aa_polling = 1;   /* the session ended meanwhile */
    start(0); tid = 2; msg(1); aux(200); msg(0); assert(bmw == "DU" && !g_ptt_release_ms); tid = 1; /* not the HMI thread: at once */
    start(0); off = 1; msg(1); assert(bmw == "D"); aux(1500); msg(0); assert(bmw == "DU" && !g_live_disp); off = 0;   /* switched off: all BMW's */
    start(0); g_aa_polling = 0; msg(1); assert(bmw == "D"); msg(0); assert(bmw == "DU"); g_aa_polling = 1;            /* no AA: all BMW's */
    start(0); g_cam_view = 1; msg(1); assert(bmw == "D"); msg(0); g_cam_view = 0;
    start(0); msg(0); assert(bmw == "U"); msg(1, 3); assert(bmw == "U???"); msg(-1); assert(bmw == "U???");
    return 0;
}
"""
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp) / "t"
    subprocess.run(["g++", "-std=c++98", "-fpermissive", "-w", "-x", "c++", "-", "-o", str(exe)], input=code.encode(), check=True)
    subprocess.run([str(exe)], check=True)
print("PASS voice button: Assistant on AA, tap to BMW, held back to AA without BMW voice control")
