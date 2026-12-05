#!/usr/bin/env python3
"""Isolated renderer probes with synthetic exploration flags, not playthroughs."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import struct
import subprocess
import sys
from PIL import Image
from game_profiles import PROFILES, CASTLEVANIA
from package_fusion import ROOT, inspect_package
from test_lid_sleep import symbol


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--game',choices=CASTLEVANIA,required=True)
    p.add_argument('--package',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    args=p.parse_args();root=args.output.resolve();root.mkdir(parents=True,exist_ok=False)
    profile=PROFILES[args.game]
    checks=[]
    def check(name,passed):checks.append(dict(name=name,passed=bool(passed)))
    source=root/'input';source.mkdir();shutil.copy2(args.package,source/profile.filename)
    # Opening inputs are ordinary controller events; no gameplay is claimed
    # after the synthetic flags/origin are installed at frame 10010.
    inputs=json.loads((ROOT/f'tests/castlevania/{args.game}-gameplay.json').read_text())
    inputs=[e for e in inputs if e['start']<10000]
    (root/'inputs.json').write_text(json.dumps(inputs))
    base=0x25428 if args.game=='cotm' else 0x8c if args.game=='hod' else 0xb4
    length=336 if args.game=='cotm' else 640
    events=[dict(frame=10010,region='main',offset=base,hex='ff'*length)]
    captures=[10000,10040]
    if args.game=='hod':
        # A fully explored, B with only its initial cell. Their bits must not mix.
        data=bytearray(640)
        for row in range(40):
            for block in range(2):struct.pack_into('<I',data,row*8+block*320,0xffffffff)
        struct.pack_into('<I',data,23*8+4,2)
        events += [dict(frame=10050,region='main',offset=base,hex=data.hex()),
                   dict(frame=10050,region='main',offset=0x70,hex='0317')]
        captures += [10080]
    (root/'memory.json').write_text(json.dumps(events))
    cmd=[sys.executable,str(ROOT/'tools/emulator_test.py'),'--core',str(ROOT/'.tools/melonds-custom/fixed/melondsds_libretro.dylib'),
         '--rom',str(args.package.resolve()),'--sd-dir',str(source),'--nds-launch-path','fat:/'+profile.filename,'--wait-package',
         '--frames','10100','--capture',','.join(map(str,captures)),'--input-script',str(root/'inputs.json'),
         '--memory-script',str(root/'memory.json'),'--press-a-start','0','--press-a-end','0','--timeout','900','--output',str(root/'probe')]
    report=dict(game=args.game,fixture='Synthetic exploration flags; Harmony castle B bit is injected. No late-game traversal is claimed.',
                package_sha256=hashlib.sha256(args.package.read_bytes()).hexdigest(),assertions=checks)
    try:
        with (root/'emulator.log').open('w') as log:subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,check=True)
        offset=symbol(ROOT/f'artifacts/{args.game}-package-runtime/debug/code_core_arm9_build_arm9.map','gCastlevaniaMapDebug')
        def state(f):return struct.unpack_from('<9I',(root/'probe'/f'ram-{f:06}.bin').read_bytes(),offset)
        data=(root/'probe/state/save/melonDS DS/dldi_sd_card'/profile.data_dir/'rom.gba').read_bytes()
        full=state(10040);check('reader_ready_and_live',full[:2]==(1,1))
        count=0
        for y in range(full[6],full[6]+20):
            for x in range(full[5],full[5]+32):
                at=y*64+x
                occupied=(data[0xd9b3c+at]>>4)!=0 if args.game=='cotm' else struct.unpack_from('<H',data,(0xdad94 if args.game=='hod' else 0x116650)+at*2)[0]!=65535
                count+=occupied
                im=Image.open(root/'probe/bottom-010040.png').convert('RGB') if x==full[5] and y==full[6] else im
                color=im.getpixel(((x-full[5])*8+3,(y-full[6]+3)*8+3))
                check(f'cell_{x}_{y}_visibility',bool(max(color))==occupied)
        check('native_metadata_matches_display_count',full[7]==count and count>20)
        check('exploration_refreshes_map',full[8]>state(10000)[8])
        if args.game=='hod':
            b=state(10080)
            check('castle_b_selected',b[4]==1 and b[1]==1)
            check('castle_a_does_not_reveal_b',b[7]==1)
            im=Image.open(root/'probe/bottom-010080.png').convert('RGB')
            check('castle_b_player_marker',min(im.getpixel(((b[2]-b[5])*8+3,(b[3]-b[6]+3)*8+3)))>=240)
    except Exception as error:
        report['error']=str(error);check('probe_completed',False)
    report['status']='passed' if all(c['passed'] for c in checks) else 'failed'
    (root/'result.json').write_text(json.dumps(report,indent=2)+'\n')
    print(report['status'],sum(c['passed'] for c in checks),'/',len(checks))
    return 0 if report['status']=='passed' else 1

if __name__=='__main__':raise SystemExit(main())
