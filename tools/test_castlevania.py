#!/usr/bin/env python3
"""Exercise Castlevania maps, real lid sleep, extraction and save reuse in melonDS."""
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
from game_profiles import PROFILES, CASTLEVANIA
from package_fusion import ROOT, inspect_package
from test_lid_sleep import symbol
from display_scale_checks import scale_events, verify_display


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--game', choices=CASTLEVANIA, required=True)
    p.add_argument('--package', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--runtime-dir', type=Path, help='Runtime directory supplying symbols for a comparison build')
    p.add_argument('--enlarged', action='store_true', help='Exercise DSi scaling in DS-mode melonDS, not a 3DS detection test')
    args = p.parse_args()
    root = args.output.resolve(); root.mkdir(parents=True, exist_ok=False)
    profile = PROFILES[args.game]
    runtime = args.runtime_dir or ROOT/f'artifacts/{args.game}-package-runtime'
    link = runtime/'debug/code_core_arm9_build_arm9.map'
    manifest = json.loads((runtime/'manifest.json').read_text())
    if args.enlarged and manifest.get('native_display'):
        p.error('--enlarged conflicts with this runtime: it uses native-size rendering on every console')
    debug = symbol(link, 'gCastlevaniaMapDebug'); sleep = symbol(link, 'gLidSleep')
    save = symbol(link, 'gSaveData')
    info = inspect_package(args.package, profile=profile)
    checks = []
    def check(name, passed):
        checks.append(dict(name=name, passed=bool(passed)))
        print(('PASS ' if passed else 'FAIL ') + name, flush=True)
    def lid(f): return dict(start=f, end=f+1, buttons=['l2','y'])
    def run(name, source, frames, captures, inputs, audio_start=None):
        script = root/(name+'-input.json'); script.write_text(json.dumps(inputs, indent=2)+'\n')
        memory = root/(name+'-memory.json')
        memory.write_text(json.dumps(scale_events(args.enlarged, symbol(link, 'gDisplayScaleMode'))))
        command = [sys.executable, str(ROOT/'tools/emulator_test.py'), '--core',
            str(ROOT/'.tools/melonds-custom/fixed/melondsds_libretro.dylib'), '--rom', str(args.package.resolve()),
            '--sd-dir', str(source), '--nds-launch-path', 'fat:/'+profile.filename, '--wait-package',
            '--frames', str(frames), '--capture', ','.join(map(str,captures)), '--capture-tcm',
            '--input-script', str(script), '--memory-script', str(memory), '--press-a-start', '0',
            '--press-a-end', '0', '--timeout', '900', '--output', str(root/name)]
        if audio_start is not None: command += ['--audio-start', str(audio_start), '--audio-end', str(frames)]
        with (root/(name+'.log')).open('w') as log:
            subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, check=True)
        return json.loads((root/name/'result.json').read_text())
    def ram(f, prefix='ram', name='first'):
        return (root/name/f'{prefix}-{f:06d}.bin').read_bytes()
    def status(f, name='first'):
        return struct.unpack_from('<8I', ram(f,name=name), sleep)
    def mapping(f): return struct.unpack_from('<9I',ram(f),debug)
    def sd(name): return root/name/'state/save/melonDS DS/dldi_sd_card'
    result = dict(game=args.game, package_sha256=info['package_sha256'], enlarged=args.enlarged,
                  runtime_directory=str(runtime), native_display=bool(manifest.get('native_display')),
                  fixture='Real inputs only; no guest memory writes. Enlarged mode only forces the host display flag.', assertions=checks)
    try:
        source = root/'input-first'; source.mkdir(); shutil.copy2(args.package,source/profile.filename)
        inputs = json.loads((ROOT/f'tests/castlevania/{args.game}-gameplay.json').read_text())
        inputs += [lid(f) for f in (4000,4200,11000,11200)]
        captures = [600,1500,3980,4050,4180,4250,10000,10490,10700,10950,11050,11180,11250,11900]
        if args.game == 'cotm': captures += list(range(11315,11400,10))
        captures.sort()
        first = run('first', source, 11900, captures, inputs, 10000)
        result['first'] = first
        check('extracts_three_payloads',first['package_boot']['extracted']==3)
        for name in ('rom.gba','bios.bin','config.json'):
            check('extracted_'+name,hashlib.sha256((sd('first')/profile.data_dir/name).read_bytes()).hexdigest()==info['payloads'][name]['sha256'])
        for f in (600,1500):
            check(f'bottom_blank_before_gameplay_{f}', Image.open(root/'first'/f'bottom-{f:06}.png').convert('RGB').getbbox() is None)
        for a,b in ((4050,4180),(11050,11180)):
            check(f'hardware_sleep_{a}',status(a)[1]==3 and status(b)[1]==3)
            check(f'guest_ram_frozen_{a}',ram(a)[:0x40000]==ram(b)[:0x40000])
            check(f'guest_iwram_frozen_{a}',ram(a,'shared-wram')==ram(b,'shared-wram'))
            check(f'save_buffer_preserved_{a}',ram(a)[save:save+32768]==ram(b)[save:save+32768])
        check('intro_wakes',status(4250)[1:4]==(0,1,1))
        check('gameplay_wakes',status(11250)[1:4]==(0,2,2))
        for f in [10000,10490,10950,11250,11900] + (list(range(11315,11400,10)) if args.game == 'cotm' else []):
            state = mapping(f)
            check(f'map_live_{f}',state[0:2]==(1,1) and state[7]>0)
            im = Image.open(root/'first'/f'bottom-{f:06}.png').convert('RGB')
            x,y = (state[2]-state[5])*8+3,(state[3]-state[6]+3)*8+3
            check(f'player_marker_{f}', 0<=x<256 and 0<=y<192 and min(im.getpixel((x,y)))>=240)
        check('map_tracks_movement',mapping(10000)[2:4]!=mapping(10490)[2:4])
        check('exploration_progresses',mapping(10490)[8]>mapping(10000)[8])
        check('guest_executes_after_sleep',ram(11250)[:0x40000]!=ram(11900)[:0x40000])
        verify_display(root/'first',link,args.enlarged,check)
        with wave.open(str(root/'first/audio.wav'),'rb') as stream:
            samples=array('h',stream.readframes(stream.getnframes()))
        ranges=first['audio_capture']['frame_ranges']
        def peak(a,b): return max((abs(s) for f,o,n in ranges if a<=f<b for s in samples[o*2:(o+n)*2]),default=0)
        check('audio_before_sleep',peak(10000,11000)>100)
        check('silent_during_sleep',peak(11050,11180)==0)
        check('audio_after_sleep',peak(11250,11900)>100)
        saved=sd('first')/profile.data_root/'rom.sav'
        previous=saved.read_bytes()
        check('separate_nonempty_save',len(previous)>0 and any(v!=255 for v in previous))
        source=root/'input-second';shutil.copytree(sd('first'),source);shutil.copy2(args.package,source/profile.filename)
        second=run('second',source,1200,[600,650,780,850,1200],[lid(620),lid(800)])
        result['second']=second
        check('second_launch_reuses_all_payloads',second['package_boot']['reused']==3 and second['package_boot']['extracted']==0)
        check('save_file_unchanged_on_second_launch',(sd('second')/profile.data_root/'rom.sav').read_bytes()==previous)
        check('second_launch_lid_sleep',status(650,'second')[1:4]==(3,1,0) and status(780,'second')[1:4]==(3,1,0))
        check('second_launch_lid_wake',status(850,'second')[1:4]==(0,1,1))
    except Exception as error:
        result['error']=str(error);check('test_completed',False)
    result['status']='passed' if all(c['passed'] for c in checks) else 'failed'
    (root/'result.json').write_text(json.dumps(result,indent=2)+'\n')
    return 0 if result['status']=='passed' else 1

if __name__=='__main__': raise SystemExit(main())
