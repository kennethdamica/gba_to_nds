#!/usr/bin/env python3
"""Launch a copied desktop release without Python/PATH and check its GUI report."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--app', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='GBA DS desktop 日本語 ') as directory:
        folder = Path(directory)
        copied = folder/args.app.name
        if args.app.is_dir():
            shutil.copytree(args.app, copied, symlinks=True)
            executable = copied/'Contents/MacOS/GBA DS'
        else:
            shutil.copy2(args.app, copied)
            executable = copied
        report = folder/'smoke.json'
        env = {k: v for k, v in os.environ.items() if not k.startswith(('PYTHON', 'PYINSTALLER', '_PYI', 'TCL_', 'TK_'))}
        env.update(PATH='', PYTHONNOUSERSITE='1')
        subprocess.run([str(executable), '--smoke-test', str(report)], cwd=folder, env=env, check=True, timeout=60)
        result = json.loads(report.read_text(encoding='utf-8'))
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open('x', encoding='utf-8') as output:
            output.write(json.dumps(result, indent=2)+'\n')
        print(json.dumps(result, indent=2))
        return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
