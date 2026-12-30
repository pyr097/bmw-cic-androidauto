"""cicaalive.log: the DSP's repeated lines are thinned out, errors and everything else are always written."""
from pathlib import Path
import re
import subprocess
import tempfile

s = (Path(__file__).resolve().parents[2] / "src/cicaalive/cicaalive.c").read_text(encoding="utf-8")
f = re.search(r"static int dsp_line_skip\(.*?\n}\n", s, re.S)[0]
code = "#include <assert.h>\n#include <stdlib.h>\n#include <string.h>\n" + f + r"""
int main(void) {
    const char *idle = "070:165.404:(019%)(0/000%/000%) waitForAudioData No Audio Data z", *st = "013:076.671:(042%)(1/000%/000%) rgb: out 1749 drop 0 err 0 | conv 4172";
    int i, n = 0;
    for (i = 0; i < 100; ++i) n += !dsp_line_skip(idle, i);
    assert(n == 6);
    for (i = n = 0; i < 3600; ++i) n += !dsp_line_skip(st, i);
    assert(n == 60 + 118 * 5);
    assert(!dsp_line_skip("013:076.671:(042%)(1/000%/000%) rgb: out 1749 drop 0 err 2 | conv 4172", 77));
    assert(!dsp_line_skip("070:1.404:(019%)(0/000%/000%) Video Decode Error= 3", 77));
    return 0;
}
"""
with tempfile.TemporaryDirectory() as t:
    (Path(t) / "t.c").write_text(code)
    subprocess.run(["gcc", "-Wall", str(Path(t) / "t.c"), "-o", str(Path(t) / "t")], check=True)
    subprocess.run([str(Path(t) / "t")], check=True)
print("PASS cicaalive.log: repeated DSP lines thinned out, errors kept")
