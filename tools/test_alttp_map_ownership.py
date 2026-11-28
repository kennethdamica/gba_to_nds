#!/usr/bin/env python3
"""Test map ownership transitions in all 14 dungeons using isolated guest-RAM fixtures."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys

from alttp_map_checks import CASES
from game_profiles import ALTTP
from package_fusion import ROOT, inspect_package


def fixture(cases):
    inputs = [dict(start=f, end=f+8, buttons=['a']) for f in range(600, 3001, 300)]
    inputs.append(dict(start=3500, end=3508, touch=[192, 12]))
    memory = [dict(frame=3400, region='main', offset=0x2000, hex='0f00'*256)]
    captures = []
    for index, case in enumerate(cases):
        d = case['dungeon']; start = 3800+index*220
        for offset, data in ((0x2CE2, (d*2).to_bytes(2, 'little')),
                             (0x2C0E, bytes([case['floor'] & 255])),
                             (0x2C0A, case['room'].to_bytes(2, 'little'))):
            memory.append(dict(frame=start, region='shared', offset=offset, hex=data.hex()))
        for delay, mask in ((0, 0x8000 >> ((d+1) % 14)), (100, 0x8000 >> d), (160, 0)):
            memory.append(dict(frame=start+delay, region='main', offset=0x2348,
                               hex=mask.to_bytes(2, 'little').hex()))
        inputs.append(dict(start=start+60, end=start+68, touch=[200, 64]))
        captures.extend(start+delay for delay in (50, 90, 150, 200))
    return inputs, memory, captures


def verify(root, cases):
    from PIL import Image
    checks = []
    def check(name, value): checks.append(dict(name=name, passed=bool(value)))
    def image(frame): return Image.open(root/f'bottom-{frame:06d}.png').convert('RGB')
    # Independent bitmap expectation for the six-character placeholder. Every
    # other pixel below the tabs must be background, including floor controls.
    glyphs = ([17,25,21,19,17,17,17], [14,17,17,17,17,17,14], [0]*7,
              [17,27,21,21,17,17,17], [14,17,17,31,17,17,17], [30,17,17,30,16,16,16])
    foreground = {(49+c*8+x, 96+y) for c, rows in enumerate(glyphs)
                  for y, bits in enumerate(rows) for x in range(5) if bits & (16 >> x)}
    reference = image(3850)
    background = reference.getpixel((0, 24))
    check(f'placeholder_reads_NO_MAP_and_hides_controls_group_{cases[0]["dungeon"]}', all(
        (r>200 and g>200 and b>150) if (x,y) in foreground else (r,g,b)==background
        for y in range(24,192) for x in range(256)
        for r,g,b in [reference.getpixel((x,y))]))
    for index, case in enumerate(cases):
        d = case['dungeon']; start = 3800+index*220
        hidden, tapped, owned, revoked = [image(start+n) for n in (50,90,150,200)]
        shared = (root/f'shared-wram-{start+50:06d}.bin').read_bytes()
        check(f'dungeon_{d}_fixture_active', shared[0x2BDC]==7 and shared[0x2CE2]==d*2)
        check(f'dungeon_{d}_other_map_does_not_unlock', hidden.tobytes()==reference.tobytes())
        check(f'dungeon_{d}_unowned_floor_tap_ignored', hidden.tobytes()==tapped.tobytes())
        gold = sum(r>230 and 160<g<215 and b<80 for r,g,b in owned.crop((8,40,136,168)).getdata())
        check(f'dungeon_{d}_acquiring_map_reveals_rooms', gold>20)
        check(f'dungeon_{d}_ownership_loss_clears_old_map', revoked.tobytes()==reference.tobytes())
    return dict(status='passed' if all(c['passed'] for c in checks) else 'failed', checks=checks,
                fixture='Dungeon identity, visited rooms and map bits seeded in isolated RAM; real touch controls. Not a natural dungeon playthrough.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--package', type=Path, required=True)
    parser.add_argument('--sd-dir', type=Path, required=True, help='Private fixture resuming in Link\'s house with the lamp')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--core', type=Path, default=ROOT/'.tools/melonds-custom/fixed/melondsds_libretro.dylib')
    args = parser.parse_args()
    if args.output.exists(): parser.error('Output must be new; original files are never overwritten')
    inspect_package(args.package, profile=ALTTP)
    root = args.output.resolve(); root.mkdir(parents=True)
    shutil.copytree(args.sd_dir, root/'input')
    shutil.copy2(args.package, root/'input'/ALTTP.filename)
    checks = []
    # Independent short boots avoid the fixture's repeating telepathy dialogue,
    # which legitimately suspends live location tracking. Do not patch it out.
    for group, cases in enumerate((CASES[:7], CASES[7:])):
        inputs, memory, captures = fixture(cases)
        for name, data in [('inputs', inputs), ('memory', memory)]:
            (root/f'{name}-{group}.json').write_text(json.dumps(data, indent=2)+'\n')
        command = [sys.executable, str(ROOT/'tools/emulator_test.py'), '--core', str(args.core.resolve()),
                   '--rom', str(args.package.resolve()), '--sd-dir', str(root/'input'), '--wait-package',
                   '--frames', '5400', '--capture', ','.join(map(str,captures)), '--timeout', '300',
                   '--input-script', str(root/f'inputs-{group}.json'), '--memory-script', str(root/f'memory-{group}.json'),
                   '--press-a-start', '0', '--press-a-end', '0', '--output', str(root/f'run-{group}')]
        with (root/f'emulator-{group}.log').open('w') as log:
            subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, check=True)
        checks.extend(verify(root/f'run-{group}', cases)['checks'])
    result = dict(status='passed' if all(c['passed'] for c in checks) else 'failed', checks=checks,
                  fixture='Two independent boots; dungeon identity, visited rooms and map bits seeded in isolated RAM. Real touch input, not natural dungeon playthroughs.')
    (root/'validation.json').write_text(json.dumps(result, indent=2)+'\n')
    print(f"{result['status']}: {root/'validation.json'}")
    return result['status']!='passed'


if __name__ == '__main__':
    sys.exit(main())
