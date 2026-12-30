"""Draws the plugin's pages for the README (docs/images/pages/*.png) as they sit in the CIC's own menu. Entries come from
AAPlugin.xml, so a page that changes is redrawn right. Drawings, not photos. Needs rsvg-convert and the Open Sans font."""
from pathlib import Path
from xml.sax.saxutils import escape
import subprocess
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs/images/pages"
NAMES = {"Espanol": "Español", "Francais": "Français", "Portugues": "Português", "Russian": "Русский"}  # as kLangName
VALUES = {"Language": "Auto", "Day/Night": "Auto (car)", "Volume boost": "Off"}
STATES = {s.get("id"): s for s in ET.parse(ROOT / "src/plugin/AAPlugin.xml").getroot().iter("hmiState")}
ROWS, TOP, STEP = 7, 74, 56  # lines the CIC shows at once
MEDIA = [("button", t) for t in ("CD/DVD", "Music collection", "External devices", "Android Auto", "Tone", "Bluetooth (audio)")]


def entries(state, status=""):
    out = []
    for c in STATES[state].find("components"):
        text = c.get("text")
        if c.tag == "label":
            out += [("label", status)] if status else []
        else:
            out.append((c.tag, NAMES.get(text, text) + (": " + VALUES[text] if text in VALUES else "")))
    return out


def rows(items, x, first, on, fill):
    o = []
    for i, (tag, text) in enumerate(items[first:first + ROWS]):
        y = TOP + i * STEP + 39
        tx = x + (38 if tag == "radiobutton" else 0)
        if text in on:
            o.append(f'<path d="M{tx-34} {y-11}l8 11 15-24" fill="none" stroke="#fff" stroke-width="4"/>')
        o.append(f'<text x="{tx}" y="{y}" font-size="31" fill="{fill}">{escape(text)}</text>')
    return "".join(o)


def page(name, state, parent, parent_title, parent_on, on=(), select=0, first=0, status=""):
    items = entries(state, status)
    y = TOP + (select - first) * STEP
    bar = 380 * min(1, ROWS / len(items))
    by = 78 + (380 - bar) * (first / max(1, len(items) - ROWS))
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1320 520" font-family="Open Sans" font-weight="500">
<defs>
<linearGradient id="r" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#30353d"/><stop offset=".5" stop-color="#3b4350"/><stop offset="1" stop-color="#4b5463"/></linearGradient>
<linearGradient id="l" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#23272e"/><stop offset="1" stop-color="#2f343d"/></linearGradient>
<linearGradient id="h" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#6b665c"/><stop offset="1" stop-color="#34363a"/></linearGradient>
<linearGradient id="g" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#8e8360"/><stop offset=".5" stop-color="#f3ebcd"/><stop offset="1" stop-color="#8e8360"/></linearGradient>
<linearGradient id="k" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#e8edf4"/><stop offset="1" stop-color="#75808f"/></linearGradient>
<radialGradient id="b" cy=".25"><stop offset="0" stop-color="#4c586a"/><stop offset=".7" stop-color="#0b0e13"/></radialGradient>
<clipPath id="s"><rect width="1280" height="480"/></clipPath>
<clipPath id="lc"><path d="M42 0Q104 240 52 480H396Q440 240 380 0Z"/></clipPath>
<clipPath id="rc"><path d="M380 0Q440 240 396 480H1238Q1262 240 1220 0Z"/></clipPath>
</defs>
<rect width="1320" height="520" rx="26" fill="#08090b"/>
<g transform="translate(20 20)" clip-path="url(#s)">
<rect width="1280" height="480" fill="#50514e"/>
<g fill="none" stroke="#a5a294" stroke-width="3" opacity=".7">{"".join(f'<path d="M0 {120+i*22}Q50 {112+i*22} 90 {150+i*20}"/>' for i in range(18))}</g>
<g clip-path="url(#lc)"><rect width="460" height="480" fill="url(#l)"/><rect width="460" height="56" fill="url(#h)"/><path d="M66 58H420" stroke="#9aa3ad" stroke-width="2"/>
<text x="118" y="40" font-size="30" fill="#c9d6e8">{escape(parent_title)}</text>{rows(parent, 166, 0, parent_on, "#b9cbe4")}</g>
<g clip-path="url(#rc)"><rect x="370" width="900" height="480" fill="url(#r)"/><rect x="370" width="900" height="56" fill="url(#h)"/><path d="M400 58H1260" stroke="#9aa3ad" stroke-width="2"/></g>
<path d="M42 0Q104 240 52 480M380 0Q440 240 396 480M1220 0Q1262 240 1238 480" fill="none" stroke="url(#g)" stroke-width="7"/>
<path d="M42 0Q104 240 52 480M380 0Q440 240 396 480M1220 0Q1262 240 1238 480" fill="none" stroke="#efe6c6" stroke-width="3"/>
<text x="464" y="40" font-size="31" fill="#fff">Android Auto</text>
<rect x="900" y="9" width="290" height="38" rx="5" fill="#24272c" stroke="#8d8d86" stroke-width="2"/><text x="1045" y="39" font-size="28" fill="#fff" text-anchor="middle">14:30</text>
{rows(items, 494, first, on, "#fff")}
<path d="M424 240L470 {y+27}H482" fill="none" stroke="#f0512c" stroke-width="3"/><circle cx="426" cy="238" r="5" fill="#f0512c"/>
<rect x="482" y="{y+2}" width="680" height="{STEP-6}" fill="none" stroke="#f0512c" stroke-width="4"/>
<path d="M1184 78Q1200 270 1186 458" fill="none" stroke="#6d7684" stroke-width="7"/>
<svg x="1170" y="{by:.0f}" width="40" height="{bar:.0f}" viewBox="1170 {by:.0f} 40 {bar:.0f}"><path d="M1184 78Q1200 270 1186 458" fill="none" stroke="#f2f5f8" stroke-width="7"/></svg>
<circle cx="412" cy="270" r="50" fill="url(#k)"/><circle cx="412" cy="270" r="40" fill="url(#b)"/><path d="M392 263v14l-13-7zM432 263v14l13-7z" fill="#dfe6ee"/>
<circle cx="78" cy="270" r="32" fill="#1a1d22" stroke="#efe6c6" stroke-width="4"/><path d="M70 284V258l20-5v26" fill="none" stroke="#efe6c6" stroke-width="4"/><circle cx="65" cy="284" r="6" fill="#efe6c6"/><circle cx="85" cy="279" r="6" fill="#efe6c6"/>
<circle cx="1242" cy="262" r="23" fill="#1a1d22" stroke="#efe6c6" stroke-width="4"/><path d="M1231 262h22M1242 251v22" stroke="#efe6c6" stroke-width="5"/>
</g></svg>'''
    subprocess.run(["rsvg-convert", "-o", str(OUT / f"{name}.png")], input=svg.encode(), check=True)


OUT.mkdir(parents=True, exist_ok=True)
MAIN_ON, SET_ON = ("AA Audio", "Autoconnect"), ("Wireless", "Now Playing", "Hold voice: back to AA", "Hold MENU: BMW menu")
main, settings = entries("10"), entries("30")
page("main", "10", MEDIA, "CD/Multimedia", ("Android Auto",), MAIN_ON, status="Now Playing: Artist - Song title")
page("settings", "30", main, "Android Auto", MAIN_ON, SET_ON)
page("settings-more", "30", main, "Android Auto", MAIN_ON, SET_ON, select=7, first=2, status="Reconnect to apply")
page("language", "31", settings, "Android Auto", SET_ON, ("Auto",))
