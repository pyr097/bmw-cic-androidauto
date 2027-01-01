"""The last line of the plugin page: the startup step, the song, and never empty when nothing plays."""
from pathlib import Path
import subprocess
import tempfile

src = (Path(__file__).resolve().parents[2] / "src/plugin/AAPlugin.cpp").read_text(encoding="utf-8")
part = src[src.index("static const char* volatile g_status_key"):src.index("static bool status_prefix(")]
log = src[src.index("static unsigned int put_str("):src.index("static unsigned int str_eq(")]
val = src[src.index("static void alog_val("):src.index("/* ---------------- UI: serialise")]
code = r"""
#include <cassert>
#include <cstdio>
#include <cstring>
#include <string>
namespace bmw { struct PluginApp {}; }
enum { MODEL_STATUS = 186 };
#define AAP_NOWPLAYING_OFF "x"
static int off, g_logs = 1; static bool file_exists(const char*) { return off; }
static std::string shown, logged; static int sent;
static void ui(bmw::PluginApp*, int id, const char* s) { assert(id == MODEL_STATUS); shown = s; ++sent; }
static const char* tr(const char* s) { return s; }
static bool str_eq(const char* a, const char* b) { return !strcmp(a, b); }
static void alog(const char* s) { logged = s; }
static unsigned put_int(char* b, unsigned n, int v) { return n + sprintf(b + n, "%d", v); }
""" + log + val + part + r"""
static std::string song; static int media(char* o, unsigned n) { snprintf(o, n, "%s", song.c_str()); return song.size(); }
int main() {
    bmw::PluginApp a; const char* up = "AA connected 100%";
    status_again(&a); assert(shown == "Now Playing: Nothing");                 /* after a CIC start */
    off = 1; status_again(&a); assert(shown == "AA disconnected"); off = 0;
    show_status(&a, "Waiting for phone 20%", false); assert(shown == "Waiting for phone 20%");
    show_status(&a, up, true); assert(shown == up);                            /* an older libcicaa: no titles */
    g_aa_media = media;
    show_status(&a, up, true); assert(shown == "Now Playing: Nothing"); sent = 0;
    show_status(&a, up, true); assert(!sent);                                  /* sent once */
    song = "A long artist - A long song"; show_status(&a, up, true); assert(shown == "Now Playing: " + song);
    song = "B - C"; show_status(&a, up, true); assert(shown == "Now Playing: B - C"); status_again(&a); assert(shown == "Now Playing: B - C");
    song = std::string(400, 'x'); show_status(&a, up, true); assert(shown.size() == 13 + 159);
    song = ""; show_status(&a, "Preparing music 70%", true); assert(shown == "Preparing music 70%");  /* a step is not hidden */
    off = 1; song = "B - C"; show_status(&a, up, true); assert(shown == up);
    alog_val("short", -5); assert(logged == "short=-5");
    alog_val(std::string(500, 'y').c_str(), -2147483647); assert(logged.size() == 144 + 12);
}
"""
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp) / "t"
    subprocess.run(["g++", "-x", "c++", "-std=c++11", "-Wall", "-Wextra", "-Wno-unused-function", "-fsanitize=address,undefined", "-", "-o", str(exe)], input=code.encode(), check=True)
    subprocess.run([str(exe)], check=True)
print("PASS the plugin page's last line: step, song, \"Now Playing: Nothing\"; long log lines are cut")
