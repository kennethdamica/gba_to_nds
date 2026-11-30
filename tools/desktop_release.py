"""Describe and archive desktop bundles, preserving macOS framework symlinks."""
import hashlib
import os
from pathlib import PurePosixPath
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


def resolve_bundle_link(files, bundle, name, target):
    """Resolve every path component, including framework Versions/Current links."""
    pending = list(PurePosixPath(name).parent.parts) + list(PurePosixPath(target).parts)
    resolved = []
    hops = 0
    while pending:
        part = pending.pop(0)
        if part == '.':
            continue
        if part == '..':
            if len(resolved) <= 1:
                raise ValueError('Desktop symlink escapes its bundle: ' + name)
            resolved.pop()
            continue
        resolved.append(part)
        if resolved[0] != bundle:
            raise ValueError('Desktop symlink escapes its bundle: ' + name)
        entry = files.get('/'.join(resolved), {})
        if 'symlink' in entry:
            hops += 1
            link = entry['symlink']
            if hops > 64 or not link or PurePosixPath(link).is_absolute() or '\\' in link:
                raise ValueError('Invalid or cyclic desktop symlink: ' + name)
            resolved.pop()
            pending = list(PurePosixPath(link).parts) + pending
    path = '/'.join(resolved)
    if (not path.startswith(bundle + '/') or
            not any(n == path or n.startswith(path + '/') for n in files)):
        raise ValueError('Missing desktop symlink target: ' + name)
    return path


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
            if (not is_link or content.decode('utf-8') != target or not target or
                    PurePosixPath(target).is_absolute() or '\\' in target):
                raise ValueError('Invalid desktop symlink: ' + name)
            resolve_bundle_link(files, bundle, name, target)
        elif (is_link or expected != dict(sha256=hashlib.sha256(content).hexdigest(), bytes=len(content))):
            raise ValueError('Desktop member provenance mismatch: ' + name)
    return {'gba-ds-pack/' + name for name in files}
