#!/usr/bin/env python3
"""Exercise Emerald lid sleep during Birch's introduction, before the map exists."""
import argparse
from array import array
import hashlib
import json
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import wave
from PIL import Image
from game_profiles import EMERALD
from package_fusion import ROOT, inspect_package
from test_lid_sleep import symbol


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--package', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--core', type=Path, default=ROOT/'.tools/melonds-custom/fixed/melondsds_libretro.dylib')
    parser.add_argument('--runtime-map', type=Path, default=ROOT/'artifacts/emerald-package-runtime/debug/code_core_arm9_build_arm9.map')
    args = parser.parse_args()
    root = args.output.resolve(); root.mkdir(parents=True, exist_ok=False)
    source = root/'input'; source.mkdir(); shutil.copy2(args.package, source/'Emerald.nds')
    info = inspect_package(args.package, profile=EMERALD)
    offset = symbol(args.runtime_map, 'gLidSleep')
    checks = []
    result = dict(package_sha256=info['package_sha256'], checks=checks)
    def check(name, passed):
        checks.append(dict(name=name, passed=bool(passed)))
        print(('PASS ' if passed else 'FAIL ')+name, flush=True)
    def ram(frame, kind='ram'):
        return (root/'run'/f'{kind}-{frame:06d}.bin').read_bytes()
    def state(frame):
        return struct.unpack_from('<8I', ram(frame), offset)
    try:
        # Stop automated dialogue at Birch's first page. Advance manually after
        # waking so a static picture or an audible looping buffer cannot pass.
        inputs = [i for i in json.loads((ROOT/'tests/emerald/new-game-input.json').read_text()) if i['start'] < 2400]
        inputs += [dict(start=f, end=f+1, buttons=['l2', 'y']) for f in (2500, 2800, 3200, 3500)]
        inputs += [dict(start=f, end=f+3, buttons=['a']) for f in (3000, 3700, 3900, 4100, 4300)]
        script = root/'inputs.json'; script.write_text(json.dumps(inputs, indent=2)+'\n')
        captures = [2400, 2490, 2560, 2700, 2790, 2860, 3100, 3260, 3490, 3560, 3800, 4500]
        command = [sys.executable, str(ROOT/'tools/emulator_test.py'), '--core', str(args.core.resolve()),
                   '--rom', str(args.package.resolve()), '--nds-launch-path', 'fat:/Emerald.nds',
                   '--sd-dir', str(source), '--wait-package', '--frames', '4500',
                   '--capture', ','.join(map(str, captures)), '--capture-tcm', '--input-script', str(script),
                   '--press-a-start', '0', '--press-a-end', '0', '--timeout', '600',
                   '--audio-start', '2400', '--audio-end', '4500', '--output', str(root/'run')]
        with (root/'run.log').open('w') as log:
            subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, check=True)
        run = json.loads((root/'run/result.json').read_text()); result['run'] = run
        check('fresh_boot_extracts_payloads', run['package_boot']['extracted'] == 3)
        check('awake_before_intro_sleep', state(2490)[1:4] == (0, 0, 0))
        for n, a, b, wake in ((1, 2560, 2790, 2860), (2, 3260, 3490, 3560)):
            check(f'intro_sleep_{n}', state(a)[1:4] == state(b)[1:4] == (3, n, n-1))
            for kind, size in (('ram', 0x40000), ('shared-wram', 0x8000)):
                check(f'{kind}_frozen_{n}', ram(a, kind)[:size] == ram(b, kind)[:size])
            check(f'intro_wake_{n}', state(wake)[1:4] == (0, n, n))
        for a, b in ((2860, 3100), (3560, 3800)):
            # gMain.vblankCounter1 advances only when the guest's IRQ executes.
            before = struct.unpack_from('<I', ram(a, 'shared-wram'), 0x22E0)[0]
            after = struct.unpack_from('<I', ram(b, 'shared-wram'), 0x22E0)[0]
            check(f'guest_vblank_resumes_{a}', 50 < ((after-before) & 0xFFFFFFFF) < 400)
        before = Image.open(root/'run/top-002490.png').convert('RGB')
        after = Image.open(root/'run/top-004500.png').convert('RGB')
        check('dialogue_advances_after_wake', sum(p != q for p, q in zip(before.getdata(), after.getdata())) > 1000)
        check('bottom_stays_blank_during_intro', all(len(set(Image.open(root/'run'/f'bottom-{f:06d}.png').getdata())) == 1 for f in captures))
        for name in ('dtcmIrqStack', 'dtcmHicodeStack', 'dtcmStack'):
            address = (symbol(args.runtime_map, name)+0x02000000) & 0x3FFF
            check(name+'_guard_intact', all(struct.unpack_from('<I', ram(f, 'dtcm'), address)[0] == 0xDEAD57AC for f in captures))
        with wave.open(str(root/'run/audio.wav'), 'rb') as audio:
            samples = array('h', audio.readframes(audio.getnframes()))
        def segment(start, end):
            return [s for f, o, n in run['audio_capture']['frame_ranges'] if start <= f < end for s in samples[o*2:(o+n)*2]]
        check('silent_while_asleep', all(max(map(abs, segment(a, b)), default=0) == 0 for a, b in ((2560, 2790), (3260, 3490))))
        for a, b in ((2400, 2490), (2860, 3100), (3560, 3800)):
            sound = segment(a, b)
            check(f'music_present_{a}', max(map(abs, sound), default=0) > 100 and len(set(sound)) > 100)
        save = root/'run/state/save/melonDS DS/dldi_sd_card'/EMERALD.data_root/'rom.sav'
        check('intro_sleep_does_not_create_game_progress', save.read_bytes() == b'\xff'*131072)
        check('package_unchanged', hashlib.sha256(args.package.read_bytes()).hexdigest() == info['package_sha256'])
    except Exception as error:
        check('suite_completed', False); result['error'] = str(error)
    result['status'] = 'passed' if all(c['passed'] for c in checks) else 'failed'
    (root/'result.json').write_text(json.dumps(result, indent=2)+'\n')
    print(f"{result['status']}: {root/'result.json'}")
    return result['status'] != 'passed'


if __name__ == '__main__':
    sys.exit(main())
