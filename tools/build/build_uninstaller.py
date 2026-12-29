"""Stage the AAPlugin uninstaller USB stick: builds/uninstall/ (+ zip).

Copy the content of builds/uninstall/ to the root of a FAT32 stick (no other
copie_scr.sh / AAP folder on it), plug it in once the CIC has fully started.
Needs builds/build/dspload from a normal build (used only to reboot the CIC if the
HDD copy is already gone); without it the CIC is restarted by hand.
"""
import shutil
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(ROOT / 'tools' / 'dev'))
from encdec_sh import transform  # noqa: E402
from build import version  # noqa: E402


def main():
    full = '--full' in sys.argv[1:]   # also deletes the logs instead of copying them to the stick
    ver = version()
    out = ROOT / 'builds'
    usb = out / ('uninstall-full' if full else 'uninstall')
    if usb.exists():
        shutil.rmtree(usb)
    mark = usb / 'AAPUNINST'
    mark.mkdir(parents=True)
    helper = out / 'build' / 'dspload'
    if helper.exists():
        shutil.copyfile(helper, mark / 'dspload')
    else:
        print('note: builds/build/dspload missing, fallback reboot helper not included')
    script = (ROOT / 'installer/uninstall_scr.plain.sh').read_text().replace('@VERSION@', ver).replace('@DELETE_LOGS@', '1' if full else '0')
    (usb / 'copie_scr.sh').write_bytes(transform(script.replace('\r\n', '\n').encode()))
    rel = out / f"AAPlugin-{'Full-' if full else ''}Uninstaller-{ver}.zip"
    with zipfile.ZipFile(rel, 'w', zipfile.ZIP_DEFLATED) as z:
        for f in sorted(usb.rglob('*')):
            if f.is_file():
                z.write(f, f.relative_to(usb).as_posix())
        z.writestr('AAPUNINST/README.txt',
                   'Copy everything to the root of a FAT32 USB stick and plug it in\r\n'
                   'after the CIC has fully started. Report: AAUNINSTALL.TXT\r\n')
    print(f'Uninstaller ready in {usb} and {rel}')


if __name__ == '__main__':
    main()
