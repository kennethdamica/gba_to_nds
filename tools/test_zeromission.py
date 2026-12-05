#!/usr/bin/env python3
"""Zero Mission native maps, intro/gameplay sleep, extraction and save reuse.

Area coverage uses emulator-only door transitions after an ordinary new game.
It is not a full playthrough. Supplied packages and existing saves are read-only.
"""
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
from game_profiles import ZEROMISSION
from package_fusion import ROOT, inspect_package
from display_scale_checks import scale_events, verify_display
from fusion_screen_checks import centered_frame, read_digit
from test_emerald import lz
from test_lid_sleep import symbol

CAPTURES = [900,2400,2550,2750,2900,7300,7900,8050,8350,8500,
            9499,10199,10899,11599,12299,12999,13699,13700]
# Room 00 fixtures from the pinned room headers and native map artwork. These
# deliberately do not repeat the runtime's edge-ink flood-fill algorithm.
ROOM_CELLS = {
    0: {(x,15) for x in range(5)},
    1: {(9,y) for y in range(5,12)},
    2: {(14,4),(14,5)}, 3: {(15,2),(15,3)}, 4: {(20,3),(20,4)},
    5: ({(x,y) for x in range(9,12) for y in range(1,3)} |
        {(x,y) for x in range(9,13) for y in range(3,8)} | {(8,5),(8,7)}),
    6: {(x,y) for x in (28,29) for y in (14,15)},
}


def warps():
    events=[]
    for area in range(7):
        # Set the destination area/door and invoke the game's own room loader.
        # Health and map-download bits are test fixtures, never runtime writes.
        for offset,data in ((0x54,bytes([area])),(0x56,b'\x01'),(0xc72,b'\0\0'),
                            (0xc75,b'\x01'),(0xbf0,b'\0'),(0x1530,b'\xe7\x03'),
                            (0x1536,b'\xe7\x03'),(0x1540,b'\x7f')):
            events.append(dict(frame=9000+area*700,region='shared',offset=offset,hex=data.hex()))
    return events


def native_map(rom, ram, shared):
    palette=list(struct.unpack_from('<80H',rom,0x411360))
    palette += palette[16:32]*2
    palette[82]=palette[83]=31|(22<<5)|(6<<10)
    palette[98]=palette[99]=0x7fff
    palette[0]=1|(2<<5)|(4<<10)
    tiles=bytearray(rom[0x40e0c4:0x4110c4]);tiles[0x2800:0x2c00]=lz(rom,0x4110c4)
    rgb=lambda c:tuple((((c>>s)&31)<<3)|(((c>>s)&31)>>3) for s in (0,5,10))
    image=Image.new('RGB',(256,160),rgb(palette[0]))
    area=shared[0x54];px,py=shared[0x59:0x5b];top=max(0,min(12,py-10))
    for y in range(20):
        for x in range(32):
            entry=struct.unpack_from('<H',ram,0x34000+2*((y+top)*32+x))[0]
            tile,bank=entry&1023,entry>>12
            if tile>=384 or tile==320 or bank>4:continue
            if (x,y+top) in ROOM_CELLS[area]:bank=6 if (x,y+top)==(px,py) else 5
            for dy in range(8):
                sy=7-dy if entry&0x800 else dy
                for dx in range(8):
                    sx=7-dx if entry&0x400 else dx
                    byte=tiles[tile*32+sy*4+sx//2];ink=(byte>>(4*(sx%2)))&15
                    image.putpixel((x*8+dx,y*8+dy),rgb(palette[bank*16+ink] if ink else palette[0]))
    return image


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--package',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--core',type=Path,default=ROOT/'.tools/melonds-custom/fixed/melondsds_libretro.dylib')
    p.add_argument('--reuse-first-run',type=Path)
    p.add_argument('--enlarged', action='store_true', help='Force the DSi display branch in DS-mode melonDS; not a 3DS hardware test')
    p.add_argument('--runtime-map',type=Path,default=ROOT/'artifacts/zeromission-package-runtime/debug/code_core_arm9_build_arm9.map')
    args=p.parse_args();root=args.output.resolve();root.mkdir(parents=True,exist_ok=False)
    info=inspect_package(args.package,profile=ZEROMISSION);checks=[]
    offset=symbol(args.runtime_map,'gLidSleep')
    save_offset=symbol(args.runtime_map,'gSaveData')
    inputs=json.loads((ROOT/'tests/zeromission/gameplay-inputs.json').read_text())
    core_hash=hashlib.sha256(args.core.read_bytes()).hexdigest()
    result=dict(package_sha256=info['package_sha256'],core_sha256=core_hash,checks=checks,
                method='Ordinary new game, real lid input, then emulator-only native room loads')
    def check(name,passed):
        checks.append(dict(name=name,passed=bool(passed)));print(('PASS ' if passed else 'FAIL ')+name,flush=True)
    def sd(name):return root/name/'state/save/melonDS DS/dldi_sd_card'
    def memory(frame,kind='ram',name='first'):return (root/name/f'{kind}-{frame:06d}.bin').read_bytes()
    def sleep(frame):return struct.unpack_from('<8I',memory(frame),offset)
    def run(name,source,frames,captures,keys,events=None,audio=False):
        script=root/f'{name}-inputs.json';script.write_text(json.dumps(keys,indent=2)+'\n')
        cmd=[sys.executable,str(ROOT/'tools/emulator_test.py'),'--core',str(args.core.resolve()),
             '--rom',str(args.package.resolve()),'--sd-dir',str(source),'--wait-package',
             '--frames',str(frames),'--capture',','.join(map(str,captures)),'--capture-tcm',
             '--input-script',str(script),'--press-a-start','0','--press-a-end','0',
             '--timeout','600','--output',str(root/name)]
        events=(events or [])+scale_events(args.enlarged,symbol(args.runtime_map,'gDisplayScaleMode'))
        if events:
            event_file=root/f'{name}-warps.json';event_file.write_text(json.dumps(events,indent=2)+'\n')
            cmd+=['--memory-script',str(event_file)]
        if audio:cmd+=['--audio-start','2300','--audio-end',str(frames)]
        with (root/f'{name}.log').open('w') as log:subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,check=True)
        return json.loads((root/name/'result.json').read_text())
    try:
        if args.reuse_first_run:
            previous=args.reuse_first_run.resolve();report=json.loads((previous/'result.json').read_text())
            if (report['status']!='passed' or report['rom_sha256']!=info['package_sha256'] or
                report['core_sha256']!=core_hash or report['input_script']!=inputs or
                report['memory_test_events']!=warps()+scale_events(args.enlarged,symbol(args.runtime_map,'gDisplayScaleMode')) or report['frames_completed']!=13700 or
                [c['frame'] for c in report['captures']]!=CAPTURES):
                raise ValueError('Reuse evidence does not match this exact acceptance scenario')
            for capture in report['captures']:
                if hashlib.sha256(Image.open(previous/capture['file']).tobytes()).hexdigest()!=capture['pixel_sha256']:
                    raise ValueError('Screenshot hash mismatch')
            shutil.copytree(previous,root/'first')
        else:
            source=root/'input-first';source.mkdir();shutil.copy2(args.package,source/ZEROMISSION.filename)
            report=run('first',source,13700,CAPTURES,inputs,warps(),True)
        result['first']=report
        check('first_launch_extracts_three_payloads',report['package_boot']['extracted']==3)
        for name in ('rom.gba','bios.bin','config.json'):
            check('payload_'+name,hashlib.sha256((sd('first')/ZEROMISSION.data_dir/name).read_bytes()).hexdigest()==info['payloads'][name]['sha256'])
        rom=(sd('first')/ZEROMISSION.data_dir/'rom.gba').read_bytes()
        for frame in (900,2400,2900):
            bottom=Image.open(root/'first'/f'bottom-{frame:06d}.png').convert('RGB')
            check(f'blank_before_gameplay_{frame}',len(bottom.getcolors(49152) or [])==1)
        for frame,area in [(7300,0),(7900,0),(8500,0)]+[(9499+a*700,a) for a in range(7)]:
            shared=memory(frame,'shared-wram');ram=memory(frame)
            check(f'live_area_{area}_{frame}',struct.unpack_from('<hh',shared,0xc70)==(4,2) and shared[0x54:0x56]==bytes([area,0]) and shared[0x13d2]==0)
            bottom=Image.open(root/'first'/f'bottom-{frame:06d}.png').convert('RGB')
            top=Image.open(root/'first'/f'top-{frame:06d}.png').convert('RGB')
            check(f'centered_gameplay_{frame}',centered_frame(top, args.enlarged) and len(top.getcolors(49152) or [])>=32)
            check(f'area_label_{frame}',''.join(read_digit(bottom,48+i*8,8) for i in range(2))==f'{area:02X}')
            expected=native_map(rom,ram,shared);expected.save(root/f'expected-map-{frame}.png')
            actual=bottom.crop((0,24,256,184))
            check(f'native_map_and_room_highlight_{frame}',actual.tobytes()==expected.tobytes())
        for start,end,count in ((2550,2750,1),(8050,8350,2)):
            check(f'hardware_sleep_{count}',sleep(start)[:4]==(0x534c4944,3,count,count-1) and sleep(end)[:4]==sleep(start)[:4])
            for kind,size in (('ram',0x40000),('shared-wram',0x8000)):
                check(f'{kind}_frozen_{count}',memory(start,kind)[:size]==memory(end,kind)[:size])
            check(f'save_buffer_preserved_{count}',memory(start)[save_offset:save_offset+32768]==memory(end)[save_offset:save_offset+32768])
        check('intro_wake',sleep(2900)[:4]==(0x534c4944,0,1,1))
        check('gameplay_wake',sleep(8500)[:4]==(0x534c4944,0,2,2))
        check('movement_after_intro_sleep',memory(7300,'shared-wram')[0x13e6:0x13e8]!=memory(7900,'shared-wram')[0x13e6:0x13e8])
        check('guest_progress_after_gameplay_wake',memory(8500,'shared-wram')[2:4]!=memory(8350,'shared-wram')[2:4])
        with wave.open(str(root/'first/audio.wav'),'rb') as stream:samples=array('h',stream.readframes(stream.getnframes()))
        ranges=report['audio_capture']['frame_ranges']
        def peak(start,end):return max((abs(s) for f,o,n in ranges if start<=f<end for s in samples[o*2:(o+n)*2]),default=0)
        check('audio_before_sleep',peak(2300,2400)>100 and peak(7900,8000)>100)
        check('audio_silent_during_sleep',peak(2550,2750)==0 and peak(8050,8350)==0)
        check('audio_after_wake',peak(2900,3000)>100 and peak(8500,8600)>100)
        saved=(sd('first')/ZEROMISSION.data_root/'rom.sav').read_bytes()
        check('separate_nonempty_save',len(saved)==32768 and any(b not in (0,255) for b in saved))
        source=root/'input-second';shutil.copytree(sd('first'),source);shutil.copy2(args.package,source/ZEROMISSION.filename)
        result['second']=run('second',source,1500,[900,1300,1500],inputs[:3])
        check('second_launch_reuses_three_payloads',result['second']['package_boot']['extracted']==0 and result['second']['package_boot']['reused']==3)
        resumed=(sd('second')/ZEROMISSION.data_root/'rom.sav').read_bytes()
        # Retail code initializes file backups and option records on this first
        # reboot (SramCheck/repair). Its primary three save slots must survive.
        check('second_launch_preserves_primary_save_slots',resumed[0x80:0x36e0]==saved[0x80:0x36e0])
        check('retail_creates_matching_slot_A_backup',resumed[0x36e0:0x4900]==saved[0x80:0x12a0])
        check('second_launch_reads_save_buffer',memory(1300,name='second')[save_offset:save_offset+32768]==resumed)
        third=root/'input-third';shutil.copytree(sd('second'),third)
        result['third']=run('third',third,1300,[900,1300],inputs[:2])
        check('initialized_save_preserved_exactly',
              (sd('third')/ZEROMISSION.data_root/'rom.sav').read_bytes()==resumed)
        verify_display(root/'first', args.runtime_map, args.enlarged, check)
        check('package_unchanged',hashlib.sha256(args.package.read_bytes()).hexdigest()==info['package_sha256'])
    except Exception as error:
        result['error']=str(error);check('suite_completed',False)
    result['status']='passed' if all(c['passed'] for c in checks) else 'failed'
    (root/'result.json').write_text(json.dumps(result,indent=2)+'\n')
    print(f"{result['status']}: {root/'result.json'}")
    if 'error' in result:print(result['error'])
    return result['status']!='passed'


if __name__=='__main__':sys.exit(main())
