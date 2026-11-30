"""Describe and archive desktop bundles, preserving macOS framework symlinks."""
import hashlib
import os
from pathlib import PurePosixPath
import posixpath
import stat
import zipfile


def desktop_name(platform):
    return 'GBA DS.exe' if platform.startswith('windows') else 'GBA DS.app'


def describe_bundle(path, base):
    members = [path] if path.is_file() else sorted(path.rglob('*'))
    return {p.relative_to(base).as_posix():
            {'symlink': os.readlink(p)} if p.is_symlink() else
            {'sha256': hashlib.sha256(p.read_bytes()).hexdigest(), 'bytes': p.stat().st_size}
            for p in members if p.is_symlink() or p.is_file()}


def archive_member(archive, path, name):
    if path.is_symlink():
        info = zipfile.ZipInfo(str(name))
        info.create_system = 3
        info.external_attr = (stat.S_IFLNK | 0o777) << 16
        archive.writestr(info, os.readlink(path))
    elif path.is_file():
        archive.write(path, name)


def validate_desktop_members(archive, report, platform):
    """Require a complete app manifest; reject escaping links and private inputs."""
    bundle = desktop_name(platform)
    files = report.get('desktop_files', {})
    entry = bundle if platform.startswith('windows') else bundle + '/Contents/MacOS/GBA DS'
    if entry not in files or not files or (not platform.startswith('windows') and
                                          bundle + '/Contents/Info.plist' not in files):
        raise ValueError('Desktop application missing from release')
    for name, expected in files.items():
        path = PurePosixPath(name)
        if (name != path.as_posix() or path.is_absolute() or '..' in path.parts or '\\' in name or
                not (name == bundle or name.startswith(bundle + '/')) or
                path.suffix.lower() in ('.gba', '.sav', '.srm', '.bios') or path.name.lower() == 'bios.bin'):
            raise ValueError('Unexpected desktop member: ' + name)
        full = 'gba-ds-pack/' + name
        info = archive.getinfo(full)
        if info.file_size > 64*1024*1024:
            raise ValueError('Unexpectedly large desktop member')
        content = archive.read(full)
        is_link = stat.S_ISLNK(info.external_attr >> 16)
        if 'symlink' in expected:
            target = expected['symlink']
            resolved = posixpath.normpath(posixpath.join(posixpath.dirname(name), target))
            if (not is_link or content.decode('utf-8') != target or posixpath.isabs(target) or
                    '\\' in target or not resolved.startswith(bundle + '/') or
                    not any(n == resolved or n.startswith(resolved + '/') for n in files)):
                raise ValueError('Invalid desktop symlink: ' + name)
        elif (is_link or expected != dict(sha256=hashlib.sha256(content).hexdigest(), bytes=len(content))):
            raise ValueError('Desktop member provenance mismatch: ' + name)
    return {'gba-ds-pack/' + name for name in files}
