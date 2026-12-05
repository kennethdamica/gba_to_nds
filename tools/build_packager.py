#!/usr/bin/env python3
"""Freeze the desktop app and CLI using an explicit per-game runtime allowlist."""
import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import zipfile
from package_fusion import ROOT
from fusion_pack import VERSION
from release_checks import validated_runtimes
from desktop_release import archive_member, describe_bundle, desktop_name


def source_revision(commit=None, state=None):
    """Wine builds receive provenance from the host, which owns Git."""
    if commit is not None or state is not None:
        if not commit or not re.fullmatch(r'[0-9a-f]{40}', commit) or state not in ('clean', 'dirty'):
            raise ValueError('Provide both a full --source-commit and --source-state clean/dirty')
        return commit, state == 'dirty'
    return (
        subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
        bool(subprocess.check_output(['git', 'status', '--porcelain'], cwd=ROOT, text=True).strip()),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT/'artifacts/packager')
    parser.add_argument('--cli-only', action='store_true', help='developer build without Tk or the desktop app')
    parser.add_argument('--source-commit', help='host Git commit for cross-builds without Git')
    parser.add_argument('--source-state', choices=('clean', 'dirty'), help='host working-tree state for cross-builds')
    args = parser.parse_args()
    try:
        git_commit, git_dirty = source_revision(args.source_commit, args.source_state)
    except ValueError as error:
        parser.error(str(error))
    if importlib.metadata.version('pyinstaller') != '6.22.3':
        parser.error('Install requirements-packager.txt in the build environment')
    if not args.cli_only:
        try:
            import tkinter
            tkinter.Tcl()
        except ImportError:
            parser.error('Desktop builds require Python with Tcl/Tk. Use a python.org installation, '
                         'or --cli-only for the developer CLI build.')
    sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    bundled, runtimes, runtime_lock = validated_runtimes()
    system = {'Darwin':'macos', 'Windows':'windows', 'Linux':'linux'}[platform.system()]
    if system == 'linux' and not args.cli_only:
        parser.error('Desktop releases target macOS and Windows. Use --cli-only on Linux.')
    machine = platform.machine().lower()
    architecture = {'amd64':'x86_64', 'aarch64':'arm64'}.get(machine, machine)
    label = f'{system}-{architecture}'
    output = args.output.resolve()/label
    if output.exists():
        parser.error(f'Choose a new output directory; preserving {output}')
    work = ROOT/'.tools/packager-build'/label
    work.mkdir(parents=True, exist_ok=True)
    output.mkdir(parents=True)
    # Never collect artifacts/, fixtures/, the user's ROM/BIOS, or a generated NDS.
    command = [sys.executable, '-m', 'PyInstaller', '--onefile', '--noupx',
               '--name', 'gba-ds-pack', '--distpath', str(output), '--workpath', str(work/'work'),
               '--specpath', str(work), '--paths', str(ROOT/'tools')]
    for destination, source in bundled.items():
        command += ['--add-data', f'{source.resolve()}:{Path(destination).parent.as_posix()}']
    command.append(str(ROOT/'tools/gba_ds_pack.py'))
    env = os.environ.copy()
    env['PYINSTALLER_CONFIG_DIR'] = str(work/'cache')
    with (output/'build.log').open('w') as log:
        subprocess.run(command, env=env, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, check=True)
    desktop_files = {}
    if not args.cli_only:
        gui_dist = work/'desktop-dist'
        # Separate distribution directory: only the final .app/EXE enters the ZIP.
        gui_command = [sys.executable, '-m', 'PyInstaller', '--noconfirm', '--noupx', '--windowed',
                       '--onedir' if system == 'macos' else '--onefile', '--name', 'GBA DS',
                       '--distpath', str(gui_dist), '--workpath', str(work/'desktop-work'),
                       '--specpath', str(work), '--paths', str(ROOT/'tools')]
        if system == 'macos':
            gui_command += ['--osx-bundle-identifier', 'com.gba-ds.packager']
        for destination, source in bundled.items():
            gui_command += ['--add-data', f'{source.resolve()}:{Path(destination).parent.as_posix()}']
        gui_command.append(str(ROOT/'tools/gba_ds_app.py'))
        with (output/'build.log').open('a') as log:
            subprocess.run(gui_command, env=env, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, check=True)
        name = desktop_name(label)
        if system == 'macos':
            shutil.copytree(gui_dist/name, output/name, symlinks=True)
        else:
            shutil.copy2(gui_dist/name, output/name)
        desktop_files = describe_bundle(output/name, output)
    executable = output/('gba-ds-pack.exe' if system == 'windows' else 'gba-ds-pack')
    readme = 'README-windows.txt' if system == 'windows' else 'README.txt'
    shutil.copy2(ROOT/'release/packager'/readme, output/'README.txt')
    shutil.copy2(ROOT/'release/packager/THIRD_PARTY_NOTICES.txt', output/'THIRD_PARTY_NOTICES.txt')
    licenses = output/'licenses'; licenses.mkdir()
    # Reviewed third-party notices accompany the archive, not the runtime data.
    notice_files = sorted((ROOT/'licenses').glob('*.txt'))
    for notice in notice_files:
        shutil.copyfile(notice, licenses/notice.name)
    for package in ('pyinstaller', 'pyinstaller-hooks-contrib', 'altgraph', 'macholib', 'packaging', 'setuptools',
                    'pefile', 'pywin32-ctypes'):
        try:
            distribution = importlib.metadata.distribution(package)
        except importlib.metadata.PackageNotFoundError:
            continue
        for path in distribution.files or []:
            if any(word in path.name.lower() for word in ('license', 'copying')):
                source = distribution.locate_file(path)
                if source.is_file():
                    shutil.copyfile(source, licenses/(package+'-'+path.name))
    import sysconfig
    for python_license in (Path(sysconfig.get_path('stdlib'))/'LICENSE.txt', Path(sys.base_prefix)/'LICENSE.txt'):
        if python_license.exists():
            shutil.copyfile(python_license, licenses/'Python-LICENSE.txt')
            break
    report = dict(version=VERSION, platform=label, python=platform.python_version(),
                  pyinstaller=importlib.metadata.version('pyinstaller'),
                  build_environment=os.environ.get('FUSION_BUILD_ENV', platform.platform()),
                  git_commit=git_commit, git_dirty=git_dirty,
                  github_run_url=(f'https://github.com/{os.environ["GITHUB_REPOSITORY"]}/actions/runs/'
                                  f'{os.environ["GITHUB_RUN_ID"]}' if os.environ.get('GITHUB_RUN_ID') else None),
                  executable_sha256=sha(executable), executable_bytes=executable.stat().st_size,
                  desktop_files=desktop_files,
                  third_party_notice_hashes={p.name:sha(p) for p in notice_files},
                  bundled_data={name:sha(path) for name,path in bundled.items()},
                  runtimes=runtimes, runtime_lock=runtime_lock, public_release_ready=False,
                  remaining_release_work=['Resolve GBARunner3/libtwl redistribution permission and remaining dependency notices',
                                          'Choose project license',
                                          'Windows game-package acceptance with user-supplied inputs and Authenticode signing' if system == 'windows'
                                          else 'Developer ID signing and notarization for macOS'],
                  source_hashes={name:sha(ROOT/name) for name in
                      ('tools/gba_ds_pack.py','tools/gba_ds_app.py','tools/desktop_packager.py','tools/desktop_release.py','tools/fusion_pack.py','tools/rom_compatibility.py','tools/rom_compatibility.json','tools/package_fusion.py','tools/fusion_profile.py','tools/nds_banner.py','tools/game_profiles.py','tools/build_packager.py','tools/release_checks.py',
                       'requirements-packager.txt','release/packager/runtime-lock.json',
                       'release/packager/'+readme)})
    if system == 'windows':
        report['source_hashes'].update({name:sha(ROOT/name) for name in
            ('tools/build_windows_packager.py', 'release/packager/windows.Dockerfile',
             'release/packager/windows-downloads.json')})
    (output/'build.json').write_text(json.dumps(report, indent=2)+'\n')
    product = 'gba-ds-cli' if args.cli_only else 'gba-ds-pack'
    archive = args.output.resolve()/f'{product}-{VERSION}-{label}-preview.zip'
    with zipfile.ZipFile(archive, 'x', zipfile.ZIP_DEFLATED) as package:
        for path in sorted(output.rglob('*')):
            if path.name != 'build.log':
                archive_member(package, path, Path('gba-ds-pack')/path.relative_to(output))
    print(json.dumps(dict(executable=str(executable), archive=str(archive),
                         archive_sha256=sha(archive), **report), indent=2))


if __name__ == '__main__':
    main()
