#!/usr/bin/env python3
"""Run the original scaler diagnostic (no retail ROM or BIOS required)."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
from package_fusion import ROOT


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--core', type=Path, default=ROOT/'.tools/melonds-custom/fixed/melondsds_libretro.dylib')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    rom = ROOT/'tests/nds_display_scale_probe/nds_display_scale_probe.nds'
    root = args.output.resolve()
    root.mkdir(parents=True, exist_ok=False)
    command = [sys.executable, str(ROOT/'tools/emulator_test.py'), '--core', str(args.core.resolve()),
               '--rom', str(rom), '--frames', '120', '--capture', '120', '--press-a-start', '0',
               '--press-a-end', '0', '--timeout', '120', '--output', str(root/'run')]
    with (root/'run.log').open('w') as log:
        subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, check=True)
    state = struct.unpack_from('<8I', (root/'run/ram-000120.bin').read_bytes(), 0x3f0000)
    checks = {
        'diagnostic_completed': state[0] == 0x5343414c and state[7] == 0x50415353,
        'all_pixels_borders_and_vram_tail': state[1] == 0 and state[4] == 0xffffffff,
        'source_and_source_tail_unchanged': state[2] == 0,
        'all_sound_callbacks_return_safely': state[3] == 22,
        'uncached_probe_finishes_in_vblank': 192 <= state[5] <= state[6] < 263,
    }
    result = dict(status='passed' if all(checks.values()) else 'failed', checks=checks,
                  diagnostic_words=state, rom_sha256=hashlib.sha256(rom.read_bytes()).hexdigest(),
                  core_sha256=hashlib.sha256(args.core.read_bytes()).hexdigest())
    (root/'result.json').write_text(json.dumps(result, indent=2)+'\n')
    print(result['status'])
    return result['status'] != 'passed'


if __name__ == '__main__':
    raise SystemExit(main())
