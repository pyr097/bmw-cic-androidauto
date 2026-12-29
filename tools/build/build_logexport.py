"""Stage the AAPlugin log export USB stick (+ zip): copies the logs, changes nothing on the CIC."""
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(ROOT / 'tools' / 'dev'))
from encdec_sh import transform  # noqa: E402
from build import version  # noqa: E402


def main():
    ver = version()
    script = (ROOT / 'installer/logs_scr.plain.sh').read_text().replace('@VERSION@', ver)
    rel = ROOT / 'builds' / f'AAPlugin-LogExport-{ver}.zip'
    rel.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(rel, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('copie_scr.sh', transform(script.replace('\r\n', '\n').encode()))
        z.writestr('AALOGEXPORT/README.txt',
                   'Copy everything to the root of a FAT32 USB stick and plug it in\r\n'
                   'after the CIC has fully started. Report: AAEXPORT.TXT\r\n')
    print(rel)


if __name__ == '__main__':
    main()
