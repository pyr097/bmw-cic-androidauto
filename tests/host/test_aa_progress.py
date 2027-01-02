"""Host checks for the CIC controls and user-facing progress text."""
from pathlib import Path
import subprocess
import tempfile
import xml.etree.ElementTree as ET

plugin = Path(__file__).resolve().parents[2] / "src/plugin"
xml = ET.parse(plugin / "AAPlugin.xml")
controls = xml.findall(".//radiobutton")
assert sorted((c.get("action"), c.get("model"), c.get("textModel")) for c in controls) == sorted([
    ("189", "246", "243"), ("204", "247", "244"), ("191", "248", "245"),
    ("197", "232", "250"), ("198", "233", "251"), ("199", "234", "252"), ("200", "235", "253"),
    ("103", "165", "153"), ("104", "166", "154"), ("105", "167", "155"), ("106", "168", "156"), ("107", "169", "157"), ("109", "170", "159")] + [
    (str(122 + k), str(270 + k), str(260 + k)) for k in range(10)])
# which entry is on which page, and every page can be reached from the main one
pages = {s.get("id"): [c.get("text") for c in s.find("components")] for s in xml.iter("hmiState")}
assert pages["10"] == ["Connect", "Disconnect", "Settings", ""]
assert pages["30"] == ["Autoconnect", "Wireless", "Sound", "Display", "Buttons and calls", "Logging", ""]
assert pages["32"] == ["AA Audio", "Volume boost", ""]
assert pages["33"] == ["Language", "Day/Night", "30 fps", "Now Playing", ""]
assert pages["34"] == ["Hold voice: back to AA", "Hold MENU: BMW menu", "Calls: stay in AA"]
target = {a.get("id"): a.get("target") for a in xml.iter("hmiAction")}
opens = {s.get("id"): {target[b.get("action")] for b in s.iter("button") if b.get("action") in target} for s in xml.iter("hmiState")}
assert opens["10"] == {"30"} and opens["30"] == {"32", "33", "34"} and opens["33"] == {"31", "20"} and set(pages) == {"10", "20", "30", "31", "32", "33", "34"}
for i in range(4):     # the choice first, then back to Display
    steps = list(xml.find(f".//combinedAction[@id='{197 + i}']/actions"))
    assert [(s.tag, s.get("target")) for s in steps] == [("raAction", None), ("hmiAction", "33")]
    assert steps[0].get("id") == str(192 + i)
page = xml.find(".//hmiState[@id='20']")
assert [c.get("text") for c in page.iter("radiobutton")] == ["Auto (car)", "Auto (phone)", "Day", "Night"]
assert xml.find(".//hmiAction[@id='196']").get("target") == "20"
assert xml.find(".//hmiState[@id='33']//button[@action='196']").get("model") == "249"
assert xml.find(".//hmiState[@id='10']//button[@action='100']").get("model") == "150"
assert xml.find(".//hmiAction[@id='100']").get("target") == "30"
assert xml.find(".//hmiAction[@id='108']").get("target") == "31"
for k in range(10):    # language: the choice, then back to Display
    steps = list(xml.find(f".//combinedAction[@id='{122 + k}']/actions"))
    assert [(s.get("id"), s.get("target")) for s in steps] == [(str(110 + k), None), (str(132 + k), "33")]
ids = [e.get("id") for tag in ("actions", "models", "hmiStates", "events") for e in xml.find(f".//{tag}").iter()
       if e.get("id") and e.tag != "property"]
assert len(ids) == len(set(ids))
for c in controls:
    assert xml.find(f".//raBoolModel[@id='{c.get('model')}']") is not None
    assert xml.find(f".//raDataModel[@id='{c.get('textModel')}']") is not None
assert xml.find(".//label").get("model") == "186"
# every raAction of the page has a handler installed by the loader
import re
header = (plugin / "aap_app.h").read_text(encoding="utf-8")
names = {m[0]: int(m[1]) for m in re.findall(r"\b(ACTION_\w+) = (\d+)", header)}
installed = {names[n] + int(k or 0) for n, k in re.findall(r"install<(ACTION_\w+)(?: \+ (\d+))?>", (plugin / "loader.cpp").read_text())}
# 211 is the AA page's keys (map_handlers_init)
assert {int(e.get("id")) for e in xml.iter("raAction") if e.get("id")} - {211} == installed
src = (plugin / "AAPlugin.cpp").read_text(encoding="utf-8")
code = """
#include <cassert>
#include "aap_i18n.h"
#define AAP_AAWIFI_ON "on"
#define AAP_AAWIFI "prog"
static int wifi;
static bool file_exists(const char*) { return wifi; }
""" + src[src.index("static unsigned int str_eq"):src.index("static void copy_str")] + src[
    src.index("static bool status_prefix"):src.index("static void aa_poll_body();")
] + """
int main() {
    g_lang = aap_lang_from_cic(4);
    assert(str_eq(tr("AA Audio"), "Audio AA"));
    assert(str_eq(tr("Logging"), "Registro"));
    assert(str_eq(tr(startup_step("starting...",0,0,0)), "Arrancando AA 10%"));
    assert(str_eq(tr(startup_step("AA: connect the phone (9 s)",0,0,0)), "Esperando móvil 20%"));
    wifi = 1; assert(str_eq(tr(startup_step("AA: connect the phone (9 s)",0,0,0)), "Esperando móvil (Wi-Fi BMW AA) 20%")); wifi = 0;
    assert(str_eq(tr(startup_step("AA: TLS handshake",0,0,0)), "Conectando móvil 30%"));
    const char *video = "AA: video 60 frames 0 KB";
    assert(str_eq(tr(startup_step(video,0,0,0)), "Preparando vídeo 50%"));
    assert(str_eq(tr(startup_step(video,0,1,0)), "Preparando música 70%"));
    assert(str_eq(tr(startup_step(video,0,0,1)), "Abriendo AA 90%"));
    assert(str_eq(tr(startup_step(video,1,1,1)), "AA conectado 100%"));
    assert(str_eq(tr(startup_step("AA: resetting the phone's USB",1,1,1)), "Reconectando móvil"));
    /* car log, C13 B1009-500-1019C set to Dutch: mmi.language 8 */
    g_lang = aap_lang_from_cic(8);
    assert(str_eq(tr("Connect"), "Verbinden"));
    g_lang = aap_lang_from_cic(7);
    assert(str_eq(tr("Connect"), "Verbinden"));
    g_lang = aap_lang_from_cic(18);
    assert(str_eq(tr("Connect"), "Połącz"));
    assert(str_eq(tr(startup_step("starting...",0,0,0)), "Uruchamianie AA 10%"));
    g_lang = aap_lang_from_cic(14);
    assert(str_eq(tr("Connect"), "Подключить"));
    assert(str_eq(tr(startup_step("starting...",0,0,0)), "Запуск AA 10%"));
    g_lang = aap_lang_from_cic(15);
    assert(str_eq(tr("Connect"), "Connecter"));
    g_lang = aap_lang_from_cic(16);
    assert(str_eq(tr("Connect"), "Conectar"));
}
"""
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp) / "progress.exe"
    subprocess.run(["g++", "-std=c++98", "-I", plugin, "-x", "c++", "-", "-o", exe],
                   input=code.encode(), check=True)
    subprocess.run([exe], check=True)
print("PASS CIC indicators, Spanish progress, Bluetooth and reconnect")
