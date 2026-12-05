#!/usr/bin/env python3
"""Exercise real lid input, hardware sleep, resume and save reuse in patched melonDS."""
import argparse
from array import array
import hashlib
import json
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import wave
from game_profiles import FUSION, ALTTP
from package_fusion import ROOT, inspect_package
from display_scale_checks import scale_events, verify_display


def symbol(link_map, name):
    found = re.findall(r'^\s+(0x[0-9a-fA-F]+)\s+' + re.escape(name) + r'\s*$', link_map.read_text(), re.M)
    if len(found) != 1:
        raise ValueError(f'Expected one {name} in {link_map}')
    return int(found[0], 16) - 0x02000000


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--game', choices=('fusion', 'alttp'), required=True)
    p.add_argument('--package', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--core', type=Path, default=ROOT/'.tools/melonds-custom/fixed/melondsds_libretro.dylib')
    p.add_argument('--enlarged', action='store_true', help='Force the DSi display branch in DS-mode melonDS; not a 3DS hardware test')
    p.add_argument('--runtime-map', type=Path)
    args = p.parse_args()
    if args.output.exists():
        p.error('Output must be new; existing saves are never overwritten')
    profile = FUSION if args.game == 'fusion' else ALTTP
    runtime = 'hardware-runtime' if args.game == 'fusion' else 'alttp-package-runtime'
    link_map = args.runtime_map or ROOT/f'artifacts/{runtime}/debug/code_core_arm9_build_arm9.map'
    offset = symbol(link_map, 'gLidSleep')
    save_offset = symbol(link_map, 'gSaveData')
    info = inspect_package(args.package, profile=profile)
    root = args.output.resolve(); root.mkdir(parents=True)
    checks = []
    def check(name, passed):
        checks.append(dict(name=name, passed=bool(passed)))
    def sd(run): return root/run/'state/save/melonDS DS/dldi_sd_card'
    def run(name, source, frames, captures, inputs, memory=None, audio_start=None):
        script = root/f'{name}-input.json'; script.write_text(json.dumps(inputs, indent=2)+'\n')
        command = [sys.executable, str(ROOT/'tools/emulator_test.py'), '--core', str(args.core.resolve()),
            '--rom', str(args.package.resolve()), '--sd-dir', str(source), '--wait-package',
            '--frames', str(frames), '--capture', ','.join(map(str, sorted(captures))), '--capture-tcm',
            '--input-script', str(script), '--press-a-start', '0', '--press-a-end', '0', '--timeout', '600',
            '--output', str(root/name)]
        events = json.loads(memory.read_text()) if memory else []
        events += scale_events(args.enlarged, symbol(link_map, 'gDisplayScaleMode'))
        if events:
            memory = root/f'{name}-memory.json'; memory.write_text(json.dumps(events))
            command += ['--memory-script', str(memory)]
        if audio_start is not None: command += ['--audio-start', str(audio_start), '--audio-end', str(frames)]
        with (root/f'{name}.log').open('w') as log:
            subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, check=True)
        return json.loads((root/name/'result.json').read_text())
    def memory(frame, prefix='ram', run_name='first'):
        return (root/run_name/f'{prefix}-{frame:06d}.bin').read_bytes()
    def status(frame, run_name='first'):
        return struct.unpack_from('<8I', memory(frame, run_name=run_name), offset)
    def lid(frame): return dict(start=frame, end=frame+1, buttons=['l2', 'y'])
    result = dict(game=args.game, package_sha256=info['package_sha256'], mailbox_offset=offset,
                  fixture='Real melonDS L2+Y lid input. Zelda ownership is seeded only in emulator RAM.',
                  assertions=checks)
    try:
        base = 30000 if args.game == 'fusion' else 21500
        baseline = ROOT/('tests/fusion/gameplay-inputs.json' if args.game == 'fusion' else 'tests/alttp/live-input.json')
        inputs = json.loads(baseline.read_text())
        inputs += [lid(base+n) for n in (100,400,700,704,900,1500)]
        # Inputs during hardware sleep must not reach the guest. Test movement
        # after the first wake, before Zelda's next scripted dialogue starts.
        inputs += [dict(start=base+200, end=base+300, buttons=['right'], touch=[32,92]),
                   dict(start=base+450, end=base+500, buttons=['right'])]
        if args.game == 'alttp':
            inputs += [dict(start=base+460, end=base+466, touch=[32,92])]
        from fusion_checks import CAPTURES as fusion_captures
        from alttp_checks import CAPTURES as zelda_captures
        captures = set(map(int, (fusion_captures if args.game == 'fusion' else zelda_captures).split(',')))
        captures |= {base+n for n in (90,130,250,390,430,510,690,730,930,1200,1490,1530,1800)}
        first = root/'input-first'; first.mkdir(); shutil.copy2(args.package, first/profile.filename)
        report = run('first', first, base+1800, captures, inputs,
                     ROOT/'tests/alttp/owned-items.json' if args.game == 'alttp' else None, base)
        result['first'] = report
        check('first_launch_extracts_payloads', report['package_boot']['extracted'] == 3)
        for name in ('rom.gba','bios.bin','config.json'):
            check(f'extracted_{name}_matches_package', hashlib.sha256((sd('first')/profile.data_dir/name).read_bytes()).hexdigest() == info['payloads'][name]['sha256'])
        if args.game == 'fusion':
            from fusion_checks import verify
            from fusion_screen_checks import verify as verify_screen
            verify(root/'first', sd('first')/profile.data_dir, check, sd('first')/profile.data_root/'rom.sav')
            verify_screen(root/'first', check, args.enlarged)
        else:
            from alttp_checks import verify
            verify(root/'first', (sd('first')/profile.data_dir/'rom.gba').read_bytes(), check, args.enlarged)
        check('starts_awake', status(base+90)[:4] == (0x534C4944,0,0,0))
        for n in (130,250,390):
            check(f'first_sleep_hardware_state_{n}', status(base+n)[:4] == (0x534C4944,3,1,0))
        check('first_wake', status(base+430)[:4] == (0x534C4944,0,1,1))
        quick = status(base+730)
        check('quick_close_open_returns_awake', quick[1] == 0 and quick[2] == quick[3] and quick[2]+quick[4] == 2)
        for n in (930,1200,1490):
            state = status(base+n)
            check(f'repeated_sleep_hardware_state_{n}', state[1] == 3 and state[2] == quick[2]+1 and state[3] == quick[3])
        state = status(base+1530)
        check('repeated_wake', state[1] == 0 and state[2] == state[3] == quick[2]+1)
        for a,b in ((130,390),(930,1490)):
            for prefix,size in (('ram',0x40000),('shared-wram',0x8000)):
                check(f'{prefix}_frozen_{a}_{b}', memory(base+a,prefix)[:size] == memory(base+b,prefix)[:size])
        before, after = (memory(base+n,'shared-wram') for n in (430,510))
        x = 0x125A if args.game == 'fusion' else 0x38F4
        check('movement_resumes_after_wake', before[x:x+2] != after[x:x+2])
        if args.game == 'alttp':
            check('touch_equips_lamp_after_wake', after[0x2C7E] == 13 and after[0x39BC] == 9)
        check('guest_executes_after_last_wake', memory(base+1530,'shared-wram') != memory(base+1800,'shared-wram'))
        with wave.open(str(root/'first/audio.wav'),'rb') as stream:
            samples = array('h', stream.readframes(stream.getnframes()))
        ranges = report['audio_capture']['frame_ranges']
        def peak(start,end):
            return max((abs(s) for f,offset,count in ranges if start<=f<end
                        for s in samples[offset*2:(offset+count)*2]),default=0)
        check('audio_present_before_sleep', peak(base,base+90)>100)
        check('audio_silent_while_asleep', peak(base+130,base+390)==0 and peak(base+930,base+1490)==0)
        check('audio_returns_after_each_wake', peak(base+430,base+690)>100 and peak(base+1530,base+1800)>100)
        saved = (sd('first')/profile.data_root/'rom.sav').read_bytes()
        check('nonempty_separate_save', len(saved)==(32768 if args.game=='fusion' else 8192) and any(b!=255 for b in saved))
        for a,b in ((130,390),(930,1490)):
            check(f'save_buffer_preserved_{a}_{b}', memory(base+a)[save_offset:save_offset+len(saved)] == memory(base+b)[save_offset:save_offset+len(saved)])
        second = root/'input-second'; shutil.copytree(sd('first'), second)
        shutil.copy2(args.package, second/profile.filename)
        result['second'] = run('second', second, 1200, {400,630,790,900,1200}, [lid(600),lid(800)])
        check('second_launch_reuses_payloads', result['second']['package_boot']['extracted']==0 and result['second']['package_boot']['reused']==3)
        check('sleep_works_before_gameplay', status(630,'second')[1:4]==(3,1,0) and status(790,'second')[1:4]==(3,1,0))
        check('title_screen_resumes', status(900,'second')[1:4]==(0,1,1))
        resumed_save = (sd('second')/profile.data_root/'rom.sav').read_bytes()
        if args.game == 'fusion':
            # Fusion initializes backup copies on its first reboot. Compare
            # the exact same input save with an ordinary boot, then require a
            # further sleep/relaunch to preserve the initialized save exactly.
            result['control'] = run('control', second, 1200, {1200}, [])
            check('relaunch_save_matches_boot_without_sleep', resumed_save ==
                  (sd('control')/profile.data_root/'rom.sav').read_bytes())
            third = root/'input-third'; shutil.copytree(sd('second'), third)
            result['third'] = run('third', third, 1200, {630,900,1200}, [lid(600),lid(800)])
            check('third_launch_sleeps_and_resumes', status(630,'third')[1:4] == (3,1,0)
                  and status(900,'third')[1:4] == (0,1,1))
            check('relaunch_preserves_initialized_save_file', resumed_save ==
                  (sd('third')/profile.data_root/'rom.sav').read_bytes())
        else:
            check('relaunch_preserves_save_file', resumed_save == saved)
        verify_display(root/'first', link_map, args.enlarged, check)
        check('package_unchanged', hashlib.sha256(args.package.read_bytes()).hexdigest()==info['package_sha256'])
    except Exception as error:
        check('suite_completed', False); result['error'] = str(error)
    result['status'] = 'passed' if all(c['passed'] for c in checks) else 'failed'
    (root/'result.json').write_text(json.dumps(result,indent=2)+'\n')
    print(f"{result['status']}: {root/'result.json'}")
    for item in checks:
        if not item['passed']: print('FAIL:',item['name'])
    return result['status']!='passed'


if __name__ == '__main__': sys.exit(main())
