"""Draws the plugin's pages for the README (docs/images/pages/*.svg) from the real layout (AAPlugin.xml) and texts
(aap_i18n.h, AAPlugin.cpp). Drawings, not photos: colours and spacing are not the CIC's. Run it after changing a page."""
from pathlib import Path
from xml.sax.saxutils import escape
import re
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs/images/pages"
LANGS = ["en", "es", "de", "fr", "it", "nl", "pt", "pl", "ru"]
ROWS = {}
for m in re.finditer(r'^ AAP_ROW\((.*)\),?\s*$', (ROOT / "src/plugin/aap_i18n.h").read_text(encoding="utf-8"), re.M):
    cells = re.findall(r'"((?:[^"\\]|\\.)*)"', m[1])
    if len(cells) == len(LANGS):
        ROWS[cells[0]] = dict(zip(LANGS, cells))
NAMES = {"Espanol": "Español", "Francais": "Français", "Portugues": "Português", "Russian": "Русский"}  # as kLangName
STATES = {s.get("id"): s for s in ET.parse(ROOT / "src/plugin/AAPlugin.xml").getroot().iter("hmiState")}


def page(name, state, about, lang="en", on=(), values={}, status="", select=0):
    tr = lambda t: ROWS[t][lang] if t in ROWS else NAMES.get(t, t)
    items = []
    for c in STATES[state].find("components"):
        if c.tag == "label":
            continue
        text = c.get("text")
        assert text in ROWS or state == "31", text
        items.append((c.tag, text, tr(text) + (": " + tr(values[text]) if text in values else "")))
    w, h, top, step = 640, 480, 84, 36
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" '
         f'aria-label="{escape(about)}" font-family="Segoe UI, Helvetica, Arial, sans-serif"><title>{escape(about)}</title>',
         f'<rect width="{w}" height="{h}" rx="18" fill="#2b2f36"/><rect x="14" y="14" width="{w-28}" height="{h-28}" fill="#14181d"/>',
         '<text x="40" y="54" font-size="25" fill="#fff" font-weight="600">Android Auto</text>',
         f'<path d="M40 69h{w-80}" stroke="#e07b28" stroke-width="2"/>']
    for i, (tag, key, text) in enumerate(items):
        y = top + i * step
        if i == select:
            o.append(f'<rect x="30" y="{y}" width="{w-60}" height="{step-2}" fill="#e07b28" opacity=".85"/>')
        if tag == "radiobutton":
            o.append(f'<rect x="43" y="{y+9}" width="17" height="17" fill="none" stroke="#c5ced8" stroke-width="2"/>')
            if key in on:
                o.append(f'<path d="M46 {y+17}l5 6 8-12" fill="none" stroke="{"#fff" if i == select else "#e07b28"}" stroke-width="3"/>')
        o.append(f'<text x="76" y="{y+25}" font-size="21" fill="#fff">{escape(text)}</text>')
    if status:
        o.append(f'<text x="40" y="{h-34}" font-size="18" fill="#a9b4bf">{escape(status)}</text>')
    (OUT / f"{name}.svg").write_text("".join(o) + "</svg>\n", encoding="utf-8")


OUT.mkdir(parents=True, exist_ok=True)
SET = {"Language": "Auto", "Day/Night": "Auto (car)", "Volume boost": "Off"}
DEFAULT = ("Wireless", "Now Playing", "Hold voice: back to AA", "Hold MENU: BMW menu")
page("main", "10", "The plugin page while Android Auto runs", on=("AA Audio", "Autoconnect"),
     status=ROWS["Now Playing"]["en"] + ": Artist - Song title")
page("settings", "30", "The Settings page", on=DEFAULT, values=SET)
page("language", "31", "The Language page with its ten choices", on=("Auto",))
page("settings-it", "30", "The Settings page in Italian", lang="it", on=DEFAULT, values=dict(SET, Language="Italiano"))
