"""Log export in an isolated tree: copies logs, leaves the CIC untouched."""
from pathlib import Path
import subprocess
import tempfile

src = (Path(__file__).resolve().parents[2] / "installer/logs_scr.plain.sh").read_text()
src = src[src.index("export PATH\n") + len("export PATH\n"):]
for path in ("mnt", "fs", "dev"):
    src = src.replace("/"+path+"/", "./"+path+"/")
src = src.replace("/bin/sync", "sync").replace("./dev/null", "/dev/null")

def run(base):
    r = subprocess.run(["bash"], input="sleep() { :; }\nsync() { :; }\n"+src, text=True, cwd=base, capture_output=True, timeout=30)
    assert r.returncode == 0, r.stderr
    return (base/"fs/usb0/AAEXPORT.TXT").read_text()

with tempfile.TemporaryDirectory() as tmp:
    base = Path(tmp)
    (base/"fs/usb0/AALOGEXPORT").mkdir(parents=True)
    (base/"mnt/hbdebug").mkdir(parents=True)
    assert "NO_LOGS_ON_CIC" in run(base)
    logs = base/"mnt/hbdebug/aap/logs"
    logs.mkdir(parents=True)
    (logs/"a.log").write_text("one")
    for n in (1, 2):
        assert "EXPORT_OK files=1" in run(base)
        assert (base/f"fs/usb0/AALOGS/{n}/a.log").read_text() == "one"
    assert (logs/"a.log").read_text() == "one"
print("PASS log export: copies, keeps the originals, numbered sets")
