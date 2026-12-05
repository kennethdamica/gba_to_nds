#!/usr/bin/env python3
"""Local Emerald package, native-map, lid sleep and save/relaunch acceptance."""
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
from display_scale_checks import scale_events, verify_display
from test_lid_sleep import symbol


def lz(rom, start):
    assert rom[start] == 0x10
    size = int.from_bytes(rom[start+1:start+4], 'little')
    at = start+4; out = bytearray()
    while len(out) < size:
        flags=rom[at]; at+=1
        for bit in range(7,-1,-1):
            if len(out)==size: break
            if flags & (1<<bit):
                a,b=rom[at:at+2]; at+=2
                count=(a>>4)+3; distance=((a&15)<<8)+b+1
                for _ in range(count): out.append(out[-distance])
            else:
                out.append(rom[at]); at+=1
    assert len(out)==size
    return out


def native_map(rom, x, y, female):
    """Independent pixel reference from the original ROM's affine map/sprite."""
    rgb=lambda c: tuple((((c>>s)&31)<<3)|(((c>>s)&31)>>3) for s in (0,5,10))
    palette=struct.unpack_from('<32H',rom,0x59F73C)
    tiles=lz(rom,0x59F77C); tilemap=lz(rom,0x5A04E0)
    image=Image.new('RGB',(240,160))
    for py in range(160):
        for px in range(240):
            tile=tilemap[(py//8)*64+px//8]
            ink=tiles[tile*64+(py%8)*8+px%8]
            image.putpixel((px,py),rgb(palette[ink-112]) if ink else rgb(1|(3<<5)|(3<<10)))
    at=0x5A082C+160*female
    colors=struct.unpack_from('<16H',rom,at)
    # Native sprite center: (section cell + cursor minima)*8+4.
    left=(x+1)*8-4; top=(y+2)*8-4
    for py in range(16):
        for px in range(16):
            tile=(py//8)*2+px//8
            byte=rom[at+32+tile*32+(py%8)*4+(px%8)//2]
            ink=(byte>>(4*(px%2)))&15
            if ink and 0<=left+px<240 and 0<=top+py<160:
                image.putpixel((left+px,top+py),rgb(colors[ink]))
    return image


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--package', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--core', type=Path, default=ROOT/'.tools/melonds-custom/fixed/melondsds_libretro.dylib')
    parser.add_argument('--reuse-first-run',type=Path,help='Reuse a completed first run with matching package/core/inputs and verified screenshots')
    parser.add_argument('--enlarged', action='store_true', help='Force the DSi display branch in DS-mode melonDS; not a 3DS hardware test')
    parser.add_argument('--runtime-map', type=Path, default=ROOT/'artifacts/emerald-package-runtime/debug/code_core_arm9_build_arm9.map')
    args=parser.parse_args()
    root=args.output.resolve(); root.mkdir(parents=True,exist_ok=False)
    info=inspect_package(args.package,profile=EMERALD)
    sleep_offset=symbol(args.runtime_map,'gLidSleep'); map_offset=symbol(args.runtime_map,'gEmeraldMapState')
    checks=[]; result=dict(package_sha256=info['package_sha256'],checks=checks)
    def check(name,passed):
        checks.append(dict(name=name,passed=bool(passed)))
        print(('PASS ' if passed else 'FAIL ')+name,flush=True)
    def sd(name):return root/name/'state/save/melonDS DS/dldi_sd_card'
    def ram(name,frame,kind='ram'):return (root/name/f'{kind}-{frame:06d}.bin').read_bytes()
    def sleep(name,frame):return struct.unpack_from('<8I',ram(name,frame),sleep_offset)
    def mapstate(name,frame):return struct.unpack_from('<8I',ram(name,frame),map_offset)
    def lid(frame):return dict(start=frame,end=frame+1,buttons=['l2','y'])
    def press(frame,key):return dict(start=frame,end=frame+3,buttons=[key])
    def run(name,source,frames,captures,inputs,audio_start=None):
        script=root/f'{name}-input.json';script.write_text(json.dumps(inputs,indent=2)+'\n')
        command=[sys.executable,str(ROOT/'tools/emulator_test.py'),'--core',str(args.core.resolve()),
            '--rom',str(args.package.resolve()),'--nds-launch-path','fat:/Emerald.nds',
            '--sd-dir',str(source),'--wait-package','--frames',str(frames),'--capture',','.join(map(str,captures)),
            '--capture-tcm','--input-script',str(script),'--press-a-start','0','--press-a-end','0',
            '--timeout','600','--output',str(root/name)]
        events=scale_events(args.enlarged,symbol(args.runtime_map,'gDisplayScaleMode'))
        if events:
            event_file=root/f'{name}-memory.json';event_file.write_text(json.dumps(events))
            command+=['--memory-script',str(event_file)]
        if audio_start is not None:command+=['--audio-start',str(audio_start),'--audio-end',str(frames)]
        with (root/f'{name}.log').open('w') as log:subprocess.run(command,stdout=log,stderr=subprocess.STDOUT,check=True)
        return json.loads((root/name/'result.json').read_text())
    try:
        inputs=json.loads((ROOT/'tests/emerald/new-game-input.json').read_text())
        inputs += [lid(f) for f in (13000,13400,13600,14000)]
        inputs += [press(15200,'start'),press(15260,'down'),press(15300,'down')]
        inputs += [press(f,'a') for f in range(15360,16000,80)]
        captures=[600,1200,2400,8500,9000,12500,12900,13060,13200,13390,13460,13590,13660,13990,14060,14500,15240,15340,15500,15800,16000]
        source=root/'input-first';source.mkdir();shutil.copy2(args.package,source/'Emerald.nds')
        if args.reuse_first_run:
            previous=args.reuse_first_run.resolve()
            first=json.loads((previous/'result.json').read_text())
            if (first['status']!='passed' or first['rom_sha256']!=info['package_sha256'] or
                first['core_sha256']!=hashlib.sha256(args.core.read_bytes()).hexdigest() or
                first['input_script']!=inputs or
                first['memory_test_events']!=scale_events(args.enlarged,symbol(args.runtime_map,'gDisplayScaleMode')) or first['frames_completed']!=16000 or
                set(c['frame'] for c in first['captures'])!=set(captures)):
                raise ValueError('First-run evidence does not match this exact acceptance case')
            for capture in first['captures']:
                pixels=Image.open(previous/capture['file']).tobytes()
                if hashlib.sha256(pixels).hexdigest()!=capture['pixel_sha256']:
                    raise ValueError('First-run screenshot hash mismatch')
            shutil.copytree(previous,root/'first')
            result['first_reused_from']=str(previous)
        else:
            first=run('first',source,16000,captures,inputs,12800)
        result['first']=first
        check('first_launch_extracts_three_payloads',first['package_boot']['extracted']==3)
        for name in ('rom.gba','bios.bin','config.json'):
            check('payload_'+name,hashlib.sha256((sd('first')/EMERALD.data_dir/name).read_bytes()).hexdigest()==info['payloads'][name]['sha256'])
        rom=(sd('first')/EMERALD.data_dir/'rom.gba').read_bytes()
        for frame in (1200,2400,8500):
            check(f'bottom_blank_before_hoenn_{frame}',mapstate('first',frame)[0]==0 and
                  len(set(Image.open(root/'first'/f'bottom-{frame:06d}.png').convert('RGB').getdata()))==1)
        for frame in (9000,12500,14500):
            state=mapstate('first',frame);r=ram('first',frame);shared=ram('first',frame,'shared-wram')
            check(f'live_littleroot_{frame}',state[:5]==(1,0,4,11,1))
            trainer=struct.unpack_from('<I',shared,0x5D90)[0]-0x02000000
            expected=native_map(rom,state[2],state[3],r[trainer+8]==1)
            actual=Image.open(root/'first'/f'bottom-{frame:06d}.png').convert('RGB').crop((8,16,248,176))
            matches=sum(all(abs(a-b)<=2 for a,b in zip(p,q)) for p,q in zip(actual.getdata(),expected.getdata()))
            check(f'original_map_and_trainer_pixels_{frame}',matches==240*160)
        for start,end in ((13060,13390),(13660,13990)):
            check(f'hardware_sleep_{start}',sleep('first',start)[1]==sleep('first',end)[1]==3)
            for kind,size in (('ram',0x40000),('shared-wram',0x8000)):
                check(f'{kind}_frozen_{start}',ram('first',start,kind)[:size]==ram('first',end,kind)[:size])
        check('first_wake',sleep('first',13460)[1:4]==(0,1,1))
        check('second_wake',sleep('first',14060)[1:4]==(0,2,2))
        check('guest_running_after_wake',ram('first',14060,'shared-wram')!=ram('first',14500,'shared-wram'))
        with wave.open(str(root/'first/audio.wav'),'rb') as audio:samples=array('h',audio.readframes(audio.getnframes()))
        ranges=first['audio_capture']['frame_ranges']
        def peak(start,end):return max((abs(s) for f,o,n in ranges if start<=f<end for s in samples[o*2:(o+n)*2]),default=0)
        check('music_before_sleep',peak(12800,12990)>100)
        check('silent_during_sleep',peak(13060,13390)==peak(13660,13990)==0)
        check('music_after_each_wake',peak(13460,13590)>100 and peak(14060,14500)>100)
        saved=(sd('first')/EMERALD.data_root/'rom.sav').read_bytes()
        check('real_128KiB_flash_save',len(saved)==131072 and any(v!=255 for v in saved))
        # A retail Emerald save sector carries this signature at offset 0xFF8.
        check('save_has_game_sector_signature',b'\x25\x20\x01\x08' in saved)
        second=root/'input-second';shutil.copytree(sd('first'),second);shutil.copy2(args.package,second/'Emerald.nds')
        result['second']=run('second',second,5000,[1200,2000,3500,4030,4390,4460,5000],
            [press(600,'start')]+[press(f,'a') for f in range(1400,3000,80)]+[lid(4000),lid(4400)])
        check('second_launch_reuses_payloads',result['second']['package_boot']['reused']==3 and result['second']['package_boot']['extracted']==0)
        check('continue_restores_hoenn_map',mapstate('second',3500)[0]==mapstate('second',5000)[0]==1)
        check('sleep_after_relaunch',sleep('second',4030)[1:4]==(3,1,0) and sleep('second',4460)[1:4]==(0,1,1))
        check('save_preserved_after_relaunch_and_sleep',(sd('second')/EMERALD.data_root/'rom.sav').read_bytes()==saved)
        verify_display(root/'first', args.runtime_map, args.enlarged, check)
        check('package_unchanged',hashlib.sha256(args.package.read_bytes()).hexdigest()==info['package_sha256'])
    except Exception as error:
        check('suite_completed',False);result['error']=str(error)
    result['status']='passed' if all(c['passed'] for c in checks) else 'failed'
    (root/'result.json').write_text(json.dumps(result,indent=2)+'\n')
    print(f"{result['status']}: {root/'result.json'}")
    return result['status']!='passed'

if __name__=='__main__':raise SystemExit(main())
