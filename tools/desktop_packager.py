"""Desktop-facing validation and packaging; usable without a window system."""
import errno
import hashlib
import os
from pathlib import Path
import zipfile

from fusion_pack import PROFILES, runtime_directory
from package_fusion import build, read_bios

GAME_NAMES = {
    'fusion': 'Metroid Fusion',
    'alttp': 'The Legend of Zelda: A Link to the Past',
    'emerald': 'Pokemon Emerald',
    'zeromission': 'Metroid Zero Mission',
    'cotm': 'Castlevania: Circle of the Moon',
    'hod': 'Castlevania: Harmony of Dissonance',
    'aos': 'Castlevania: Aria of Sorrow',
}


class InputError(ValueError):
    def __init__(self, message, details=''):
        super().__init__(message)
        self.details = details


def validate_game(path):
    path = Path(path)
    if path.suffix.lower() == '.zip':
        raise InputError('Extract your game ZIP first, then choose the .gba file inside.')
    if not path.is_file():
        raise InputError('This game file cannot be found. Choose it again.')
    if path.stat().st_size not in {p.rom_bytes for p in PROFILES.values()}:
        raise InputError('This is not a supported game file. Choose an original USA .gba file (8 or 16 MiB).')
    digest = hashlib.sha1(path.read_bytes()).hexdigest()
    profile = next((p for p in PROFILES.values() if p.rom_sha1 == digest), None)
    if profile is None:
        raise InputError(
            'This version is not supported. Choose a supported original USA revision-0 game. '
            'Supported games: ' + ', '.join(GAME_NAMES.values()) + '. Modified games are not supported in this app.',
            'Selected game SHA-1: ' + digest)
    return profile


def validate_bios(path):
    try:
        read_bios(Path(path))
    except (ValueError, zipfile.BadZipFile, RuntimeError, NotImplementedError) as error:
        raise InputError('Choose the original GBA BIOS (16 KiB), or a ZIP containing it. '
                         'This file is not a supported BIOS.', str(error)) from error


def create_package(rom, bios, output):
    """Recheck inputs at build time; the builder verifies and atomically publishes."""
    rom, bios, output = Path(rom), Path(bios), Path(output)
    profile = validate_game(rom)
    validate_bios(bios)
    if output.suffix.lower() != '.nds':
        raise InputError('Choose a filename ending in .nds.')
    if os.path.lexists(output):
        raise InputError('A file already exists at this location. Choose a different name or folder. '
                         'Your existing file has been kept.')
    report = build(runtime_directory(profile), rom, bios, output,
                   write_manifest=False, profile=profile)
    return profile, report


def friendly_error(error):
    if isinstance(error, InputError):
        return str(error)
    if isinstance(error, FileExistsError):
        return 'A file already exists there. Choose a different name or folder. Your existing file has been kept.'
    if isinstance(error, PermissionError):
        return 'This location cannot be read or written. Check file permissions or choose another folder.'
    if isinstance(error, FileNotFoundError):
        return 'A required file is missing. Choose your inputs again. If this continues, extract a fresh copy of the app.'
    if isinstance(error, OSError) and error.errno == errno.ENOSPC:
        return 'There is not enough free space. Free some space or choose another drive, then try again.'
    return 'The file could not be processed. Your existing files have been kept. Copy the details below for help.'
