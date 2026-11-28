#!/usr/bin/env python3
"""Exercise Save and Quit, reload, and save persistence using a private house save."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

from game_profiles import ALTTP
from package_fusion import ROOT, inspect_package


def verify_quit(root, check):
    from PIL import Image
    from alttp_checks import native_highlight

    def shared(frame):
        return (root / f'shared-wram-{frame:06d}.bin').read_bytes()

    before = shared(4500)
    check('save_menu_before_quit', before[0x6D10] == 13 and before[0x2BDC] == 14)
    after = shared(5500)
    check('quit_returns_to_file_select', after[0x6D10] == 8)
    top = Image.open(root / 'top-005500.png').convert('RGB')
    check('file_select_is_drawn', len(set(top.getdata())) > 64)
    bottom = Image.open(root / 'bottom-005500.png').convert('RGB')
    check('bottom_blank_outside_game', bottom.getbbox() is None)
    for frame in (8200, 8600):
        data = shared(frame)
        check(f'reloaded_house_gameplay_{frame}', data[0x6D10] == 13 and data[0x2BDC] == 7)
        check(f'reloaded_lamp_equipped_{frame}', data[0x2C7E] == 13)
        bottom = Image.open(root / f'bottom-{frame:06d}.png').convert('RGB')
        check(f'inventory_returns_{frame}', len(set(bottom.getdata())) > 8 and native_highlight(root, frame, 13))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--package', type=Path, required=True)
    parser.add_argument('--sd-dir', type=Path, required=True,
                        help='Private SD fixture with a save that resumes in Link\'s house with the lamp')
    parser.add_argument('--core', type=Path, default=ROOT / '.tools/melonds-custom/fixed/melondsds_libretro.dylib')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error('Output must be new; existing saves are never overwritten')
    inspect_package(args.package, profile=ALTTP)
    save_relative = ALTTP.data_root / 'rom.sav'
    original_save = args.sd_dir / save_relative
    if not original_save.is_file():
        parser.error('SD fixture must contain the Zelda profile\'s rom.sav')
    original = original_save.read_bytes()
    root = args.output.resolve()
    root.mkdir(parents=True)
    checks, runs = [], {}

    def check(name, passed):
        checks.append(dict(name=name, passed=bool(passed)))

    def run(name, source, live):
        command = [sys.executable, str(ROOT / 'tools/emulator_test.py'),
                   '--core', str(args.core.resolve()), '--rom', str(args.package.resolve()),
                   '--sd-dir', str(source), '--wait-package', '--capture-tcm',
                   '--frames', '8600' if live else '1200', '--capture',
                   '4500,4800,5500,6200,7200,8200,8600' if live else '1200',
                   '--press-a-start', '0', '--press-a-end', '0', '--timeout', '300',
                   '--output', str(root / name)]
        if live:
            command += ['--input-script', str(ROOT / 'tests/alttp/save-quit-input.json')]
        with (root / f'{name}.log').open('w') as log:
            subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, check=True)
        runs[name] = json.loads((root / name / 'result.json').read_text())
        return root / name / 'state/save/melonDS DS/dldi_sd_card'

    try:
        first = root / 'input'
        shutil.copytree(args.sd_dir, first)
        shutil.copy2(args.package, first / ALTTP.filename)
        saved_sd = run('quit-reload', first, True)
        verify_quit(root / 'quit-reload', check)
        saved = (saved_sd / save_relative).read_bytes()
        check('valid_save_size', len(saved) == 8192 and any(b != 255 for b in saved))
        second = root / 'input-second'
        shutil.copytree(saved_sd, second)
        shutil.copy2(args.package, second / ALTTP.filename)
        second_sd = run('second', second, False)
        check('second_launch_preserves_saved_game', (second_sd / save_relative).read_bytes() == saved)
        boot = runs['second']['package_boot']
        check('second_launch_reuses_payloads', boot['reused'] == 3 and boot['extracted'] == 0)
    except Exception as error:
        check('suite_completed', False)
        runs['error'] = str(error)
    check('source_save_untouched', original_save.read_bytes() == original)
    result = dict(status='passed' if all(c['passed'] for c in checks) else 'failed',
                  fixture='Private US Zelda save: Link\'s house, lamp acquired; real menu/button input, no RAM injection.',
                  package_sha256=hashlib.sha256(args.package.read_bytes()).hexdigest(),
                  assertions=checks, runs=runs)
    (root / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
    print(f"{result['status']}: {root / 'result.json'}")
    return result['status'] != 'passed'


if __name__ == '__main__':
    sys.exit(main())
