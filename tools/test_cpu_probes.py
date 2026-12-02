#!/usr/bin/env python3
"""Run original ARM9 abort/cache regressions; no game or BIOS inputs required."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from PIL import Image
from package_fusion import ROOT


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--core',type=Path,default=ROOT/'.tools/melonds-custom/fixed/melondsds_libretro.dylib')
    p.add_argument('--output',type=Path,required=True)
    args=p.parse_args();root=args.output.resolve();root.mkdir(parents=True,exist_ok=False)
    checks=[]
    for name,count in (('nds_mpu_probe',5),('nds_icache_probe',8)):
        binaries=list((ROOT/'tests'/name).glob('*.nds'))
        if len(binaries)!=1:raise ValueError('Build exactly one diagnostic NDS in '+name)
        command=[sys.executable,str(ROOT/'tools/emulator_test.py'),'--core',str(args.core.resolve()),
            '--rom',str(binaries[0]),'--frames','120','--capture','120','--press-a-start','0',
            '--press-a-end','0','--timeout','120','--output',str(root/name)]
        with (root/(name+'.log')).open('w') as log:subprocess.run(command,stdout=log,stderr=subprocess.STDOUT,check=True)
        pixels=Image.open(root/name/'top-000120.png').convert('RGB')
        for n in range(count):
            # Existing MPU probe uses 40-pixel rows (last one is cropped).
            y=min(191,n*40+10) if count==5 else n*24+12
            passed=all(g>240 and r<10 and b<10 for r,g,b in pixels.crop((8,y,248,y+1)).getdata())
            checks.append(dict(name=f'{name}_{n+1}',passed=passed))
    result=dict(status='passed' if all(c['passed'] for c in checks) else 'failed',checks=checks,
                core_sha256=hashlib.sha256(args.core.read_bytes()).hexdigest())
    (root/'result.json').write_text(json.dumps(result,indent=2)+'\n')
    print(result['status']);return result['status']!='passed'

if __name__=='__main__':raise SystemExit(main())
