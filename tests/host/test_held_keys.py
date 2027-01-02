"""MENU short / held (the real key hook) and the Settings page's language and toggles."""
from pathlib import Path
import subprocess
import tempfile

plugin = Path(__file__).resolve().parents[2] / "src/plugin"
s = (plugin / "AAPlugin.cpp").read_text(encoding="utf-8")
part = lambda a, b: s[s.index(a):s.index(b, s.index(a))]

keys = r"""
#include <cassert>
#include <string>
#define AAP_HOLDMENU_OFF "holdmenu.off"
#define MENU_HOLD_MS 650UL
enum { OPT_PAGE_CIC_MENU = 2, CICAA_IN_KEY = 1 };
enum { CIC_KEY_MENU = 1, CIC_KEY_OPTION = 3, CIC_KEY_MEDIA = 4, CIC_KEY_TEL = 6, CIC_KEY_NAV = 7 };
enum { AA_KEY_HOME = 3, AA_KEY_CALL = 5, AA_KEY_MEDIA = 65537, AA_KEY_NAVIGATION = 65538 };
typedef int (*HkKeyFn)(void*, unsigned, int, int, int*);
static int g_live_disp, g_live_user, g_cam_view, g_cam_menu, g_focus_left, g_opt_page, g_park_want, g_tk_appmgr_ok = 1;
static int g_menu_swallowed, g_home_held, g_opt_held, off, stock;
static unsigned g_ui_key_held;
static volatile unsigned long g_menu_down_ms; static volatile int g_menu_left;
static unsigned long now = 1000;
static long mono_ms() { return now; }
static bool file_exists(const char*) { return off; }
static void alog(const char*) {}
static void alog_val(const char*, int) {}
static void auto_request(int) {}
static std::string sent;
static int busy() { return 1; }
static int input(int, int code, int down) { if (code == AA_KEY_HOME) sent += down ? 'D' : 'U'; return 0; }
static int (*g_aa_busy)() = busy; static int (*g_aa_input)(int, int, int) = input;
static int orig(void*, unsigned, int, int, int*) { ++stock; return 0; }
static unsigned long g_tk_orig = (unsigned long)&orig;
""" + part("static void menu_hold_leave() {", "static void tui_key_install(") + r"""
static void press(int down, int is_long = 0) { hk_key_hook(0, CIC_KEY_MENU, down, is_long, 0); }
static void reset() { g_live_disp = g_live_user = 1; g_park_want = g_opt_page = 0; sent = ""; stock = 0; }
int main() {
    reset(); press(1); assert(sent == ""); now += 200; press(0); assert(sent == "DU" && !g_park_want && !stock);
    /* held: the timer (aux thread) or the CIC's long-press notice leaves AA once; nothing goes to the phone or CIC */
    reset(); press(1); now += 700; menu_hold_leave(); assert(g_park_want && g_opt_page == 2 && !g_live_user);
    g_live_disp = 0; press(1); press(1, 1); press(0); assert(sent == "" && !stock);
    reset(); press(1); press(1, 1); assert(g_park_want && g_opt_page == 2); g_live_disp = 0; press(0); assert(sent == "" && !stock);
    reset(); press(1); now += 900; press(0); assert(g_park_want && sent == "");     /* timer missed it: decided on release */
    /* outside AA MENU is the CIC's */
    reset(); g_live_disp = 0; press(1); press(0); assert(stock == 2 && sent == "" && !g_park_want);
    /* switched off: down and up go to the phone as before */
    off = 1; reset(); press(1); now += 900; press(0); assert(sent == "DU" && !g_park_want);
    return 0;
}
"""

settings = r"""
#include <cassert>
#include <cstdio>
#include <cstring>
#include <fcntl.h>
#include <unistd.h>
#include <string>
#include <map>
#define AAP_LANG_TXT "lang.txt"
#define AAP_BOOST_LVL "boost.lvl"
#define AAP_FPS30_ON "fps30.on"
#define AAP_AAWIFI_ON "aawifi.on"
#define AAP_WIFI_USEROFF "aawifi.useroff"
#define AAP_NOWPLAYING_OFF "nowplaying.off"
#define AAP_HOLDVOICE_OFF "holdvoice.off"
#define AAP_HOLDMENU_OFF "holdmenu.off"
#define AAP_CALLVIEW_ON "callview.on"
#define AAP_VERSION "9"
#include "aap_i18n.h"
enum { ACTION_BOOST = 102, ACTION_FPS, ACTION_WIRELESS, ACTION_NOWPLAYING, ACTION_HOLDVOICE, ACTION_HOLDMENU, ACTION_CALLVIEW = 109,
       MODEL_TEXT_CALLVIEW = 159, MODEL_TEXT_PAGES = 160, MODEL_CALLVIEW_ON = 170,
       ACTION_LANG_FIRST = 110, MODEL_BTN_SETTINGS = 150, MODEL_BTN_LANG, MODEL_BTN_BOOST, MODEL_TEXT_FPS = 153,
       MODEL_HINT = 158, MODEL_LANG_TEXT = 260, MODEL_FPS_ON = 165, MODEL_LANG_ON = 270 };
static std::map<unsigned, std::string> text; static std::map<unsigned, bool> on;
namespace bmw { struct PluginApp { void updateModel(unsigned m, bool v) { on[m] = v; } }; }
struct UiGuard {};
static int g_aa_polling; static char g_media_shown[220];
static void ui(bmw::PluginApp*, unsigned m, const char* v) { text[m] = tr(v); }
static bool file_exists(const char* p) { return !access(p, F_OK); }
static unsigned put_str(char* d, unsigned n, const char* v) { while (*v) d[n++] = *v++; return n; }
static void put_file(const char* p, const char* v) { FILE* f = fopen(p, "w"); fputs(v, f); fclose(f); }
static void alog(const char*) {}
static void alog_val(const char*, int) {}
static void status_line(bmw::PluginApp*);
""" + part("enum { LANG_CHOICES = 10 }", "static void status_line(bmw::PluginApp* app) {\n    g_dra_mode") + r"""
static void status_line(bmw::PluginApp* app) { settings_page(app); }
int main() {
    bmw::PluginApp app;
    /* Auto: the CIC's language when it has a translation, else English */
    static const int cic[][2] = {{1, AAP_DE}, {4, AAP_ES}, {5, AAP_IT}, {6, AAP_FR}, {7, AAP_NL}, {8, AAP_NL}, {14, AAP_RU}, {17, AAP_PT}, {18, AAP_PL}, {3, AAP_EN}};
    for (unsigned i = 0; i < sizeof cic / sizeof cic[0]; ++i) { g_lang_raw = cic[i][0]; apply_language(); assert(g_lang == cic[i][1]); }
    g_lang_raw = 1;
    assert(onSetting(&app, ACTION_LANG_FIRST + 3) && g_lang == AAP_IT && on[MODEL_LANG_ON + 3] && !on[MODEL_LANG_ON]);
    assert(text[MODEL_BTN_LANG] == "Lingua: Italiano" && text[MODEL_BTN_SETTINGS] == "Impostazioni");
    assert(onSetting(&app, ACTION_LANG_FIRST) && g_lang == AAP_DE && !file_exists(AAP_LANG_TXT));
    assert(onSetting(&app, ACTION_LANG_FIRST + 1) && g_lang == AAP_EN);
    /* every choice is stored and read back */
    for (int i = 1; i < LANG_CHOICES; ++i) {
        assert(onSetting(&app, ACTION_LANG_FIRST + i) && g_lang == kLangs[i] && lang_choice() == i && on[MODEL_LANG_ON + i]);
    }
    assert(text[MODEL_LANG_TEXT + 9] == kLangName[9]);
    onSetting(&app, ACTION_LANG_FIRST + 1);
    /* defaults */
    assert(!on[MODEL_FPS_ON] && !on[MODEL_FPS_ON + 1] && on[MODEL_FPS_ON + 2] && on[MODEL_FPS_ON + 3] && on[MODEL_FPS_ON + 4]);
    assert(text[MODEL_BTN_BOOST] == "Volume boost: Off" && text[MODEL_HINT] == "AAPlugin 9");
    onSetting(&app, ACTION_BOOST); assert(text[MODEL_BTN_BOOST] == "Volume boost: +4.5 dB");
    onSetting(&app, ACTION_BOOST); assert(boost_level() == 2);
    onSetting(&app, ACTION_BOOST); assert(boost_level() == 0 && !file_exists(AAP_BOOST_LVL));
    g_aa_polling = 1; onSetting(&app, ACTION_FPS); assert(on[MODEL_FPS_ON] && text[MODEL_HINT] == "Reconnect to apply");
    g_aa_polling = 0; settings_page(&app); assert(text[MODEL_HINT] == "AAPlugin 9");
    onSetting(&app, ACTION_WIRELESS); assert(file_exists(AAP_AAWIFI_ON) && !file_exists(AAP_WIFI_USEROFF));
    onSetting(&app, ACTION_WIRELESS); assert(!file_exists(AAP_AAWIFI_ON) && file_exists(AAP_WIFI_USEROFF));
    for (unsigned a = ACTION_NOWPLAYING; a <= ACTION_HOLDMENU; ++a) { onSetting(&app, a); assert(!on[MODEL_FPS_ON + a - ACTION_FPS]); }
    settings_page(&app); assert(!on[MODEL_CALLVIEW_ON] && text[MODEL_TEXT_CALLVIEW] == "Calls: stay in AA");      /* off by default */
    onSetting(&app, ACTION_CALLVIEW); assert(on[MODEL_CALLVIEW_ON]); onSetting(&app, ACTION_CALLVIEW); assert(!on[MODEL_CALLVIEW_ON]);
    assert(!onSetting(&app, 999));
    return 0;
}
"""
with tempfile.TemporaryDirectory() as tmp:
    for name, code in (("keys", keys), ("settings", settings)):
        exe = Path(tmp) / name
        subprocess.run(["g++", "-std=c++98", "-fpermissive", "-w", "-I", str(plugin), "-x", "c++", "-", "-o", str(exe)],
                       input=code.encode("utf-8"), check=True)
        subprocess.run([str(exe)], check=True, cwd=tmp)
print("PASS MENU tap / hold and the Settings page")

# Now Playing: the protobuf walk of libcicaa on good and broken messages
core = (plugin.parent / "libcicaa/aa_core.c").read_text(encoding="utf-8")
audio = (plugin.parent / "libcicaa/aa_audio.h").read_text(encoding="utf-8")
block = audio[audio.index("static int audio_var("):audio.index("}", audio.index("o+=(size_t)x;")) + 1] + "\n    } return 0;\n}\n"
block += core[core.index("static pthread_mutex_t g_media_mu"):core.index("static void pb_s32(")]
code = r"""
#include <assert.h>
#include <pthread.h>
#include <stdio.h>
#include <string.h>
""" + block + r"""
int main(void) {
    char song[80], artist[64], out[160];
    const unsigned char ok[] = {0x0a, 4, 'S', 'o', 'n', 'g', 0x12, 2, 'M', 'e', 0x20, 0x96, 1};
    media_metadata(ok, sizeof ok, song, sizeof song, artist, sizeof artist);
    media_line_set(artist, song);
    assert(cicaa_media(out, sizeof out) == 9 && !strcmp(out, "Me - Song"));
    for (size_t n = 0; n < sizeof ok; ++n) media_metadata(ok, n, song, sizeof song, artist, sizeof artist);
    const unsigned char bad[] = {0x0a, 0xff, 0xff, 0xff, 0xff, 0x7f, 'x'};
    media_metadata(bad, sizeof bad, song, sizeof song, artist, sizeof artist); assert(!song[0]);
    const unsigned char utf[] = {0x0a, 4, 'a', 0xc3, 0xa8, 'b'};
    media_metadata(utf, sizeof utf, song, 3, artist, sizeof artist); assert(!strcmp(song, "a"));
    media_line_set("", ""); assert(!cicaa_media(out, sizeof out));
    /* calls: {state, duration, number}; signal strength; none, ringing, in a call, a second one that rings, over, broken */
    const unsigned char none[] = {0x10, 3}, ring[] = {0x0a, 7, 0x08, 4, 0x10, 0, 0x1a, 1, '1', 0x10, 3}, call[] = {0x0a, 5, 0x08, 1, 0x10, 0x96, 1},
        two[] = {0x0a, 4, 0x08, 4, 0x10, 0, 0x0a, 4, 0x08, 2, 0x10, 9}, over[] = {0x0a, 4, 0x08, 3, 0x10, 9}, cut[] = {0x0a, 90, 0x08, 4};
    assert(cicaa_call() == -1 && !phone_calls(none, 0) && !phone_calls(none, sizeof none) && phone_calls(ring, sizeof ring) == 1);
    assert(phone_calls(call, sizeof call) == 2 && phone_calls(two, sizeof two) == 2 && !phone_calls(over, sizeof over) && phone_calls(cut, sizeof cut) == -1);
    for (size_t n = 0; n < sizeof ring; ++n) phone_calls(ring, n);
    return 0;
}
"""
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp) / "media"
    subprocess.run(["gcc", "-std=gnu99", "-x", "c", "-", "-o", str(exe), "-lpthread"], input=code.encode(), check=True)
    subprocess.run([str(exe)], check=True)
print("PASS Now Playing metadata")
