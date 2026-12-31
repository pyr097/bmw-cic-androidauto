"""Input queue: nothing left over for the next session, GPS cannot fill it."""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2] / "src"

def cut(text, start, end):
    at = text.index(start)
    return text[at:text.index(end, at)]

core = (root / "libcicaa/aa_core.c").read_text()
lib = (root / "libcicaa/cicaa.c").read_text()
code = r"""
#include <assert.h>
#include <pthread.h>
#include <stdio.h>
#include "aap_paths.h"
#define CICAA_HOST_TEST
static unsigned long long t_us; static unsigned long long mono_us(void) { return t_us; }
""" + cut(core, "static pthread_mutex_t g_inmu", "static volatile int g_proj ") \
    + cut(core, "void aa_input_flush(void)", "int cicaa_projection(void)") + r"""
static volatile int g_busy;
static char g_result[192], g_status[128];
static void *worker(void *u) { return u; }
""" + cut(lib, "int cicaa_start(void)", "const char *cicaa_status") + r"""
int main(void) {
    int i, lat, lon; unsigned long long at;
    for (i = 0; i < 100; i++) cicaa_input(CICAA_IN_LOCATION, i, i);
    assert(!cicaa_input(CICAA_IN_BYEBYE, 0, 0));
    assert(g_inw - g_inr == 1);
    g_busy = 1; assert(cicaa_start() == 1 && g_inw - g_inr == 1);   /* running session: kept */
    g_busy = 0; assert(cicaa_start() == 0 && g_inw == g_inr);
    for (i = 0; i < 32; i++) assert(!cicaa_input(CICAA_IN_KEY, 1, 1));
    assert(cicaa_input(CICAA_IN_KEY, 1, 1) == -1);
    /* the position: only the newest, once, never an old one or one from before this session; also with a full queue */
    assert(!gps_take(&lat, &lon, &at));
    t_us = 5000000; assert(!cicaa_input(CICAA_IN_LOCATION, 1, 2)); t_us += 1000; assert(!cicaa_input(CICAA_IN_LOCATION, 3, 4));
    t_us += GPS_MAX_AGE_US; assert(gps_take(&lat, &lon, &at) && lat == 3 && lon == 4 && at == 5001000 && !gps_take(&lat, &lon, &at));
    cicaa_input(CICAA_IN_LOCATION, 5, 6); t_us += GPS_MAX_AGE_US + 1; assert(!gps_take(&lat, &lon, &at));
    cicaa_input(CICAA_IN_LOCATION, 7, 8); aa_input_flush(); assert(!gps_take(&lat, &lon, &at));
    return 0;
}
"""

with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp) / "test.exe"
    subprocess.run(["gcc", "-std=gnu99", "-I", root / "common", "-x", "c", "-", "-o", exe, "-lpthread"], input=code, text=True, check=True)
    subprocess.run([exe], check=True)
print("PASS input queue emptied per session, room kept for Disconnect")
