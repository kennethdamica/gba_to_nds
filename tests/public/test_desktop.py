"""Desktop preflight and archive protections without Tk or proprietary files."""
from dataclasses import replace
import errno
import hashlib
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'tools'))
from desktop_packager import InputError, create_package, friendly_error, validate_bios, validate_game
from desktop_release import archive_member, describe_bundle, resolve_bundle_link, validate_desktop_members
from game_profiles import FUSION


class DesktopTests(unittest.TestCase):
    def test_game_detection_uses_contents_not_filename(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'renamed game.gba'
            data = b'Original synthetic fixture'
            path.write_bytes(data)
            profile = replace(FUSION, rom_sha1=hashlib.sha1(data).hexdigest())
            with patch('desktop_packager.ROM_BYTES', len(data)), patch('desktop_packager.PROFILES', {'fusion': profile}):
                self.assertEqual(validate_game(path), profile)
                path.write_bytes(b'x' * len(data))
                with self.assertRaisesRegex(InputError, 'version is not supported'):
                    validate_game(path)

    def test_invalid_game_and_bios_explain_next_step(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'wrong.gba'
            path.write_bytes(b'not a game')
            with self.assertRaisesRegex(InputError, 'original USA'):
                validate_game(path)
            with self.assertRaisesRegex(InputError, 'Extract'):
                validate_game(path.with_suffix('.zip'))
            with self.assertRaisesRegex(InputError, 'cannot be found'):
                validate_game(path.with_name('missing.gba'))
            with self.assertRaisesRegex(InputError, 'original GBA BIOS'):
                validate_bios(path)
            zipped = path.with_suffix('.zip')
            with zipfile.ZipFile(zipped, 'w') as archive:
                archive.writestr('readme.txt', 'Original test fixture')
            with self.assertRaises(InputError):
                validate_bios(zipped)

    def test_existing_output_never_reaches_builder(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)/'game.nds'
            output.write_bytes(b'keep this')
            with patch('desktop_packager.validate_game', return_value=FUSION), \
                    patch('desktop_packager.validate_bios'), patch('desktop_packager.build') as build:
                with self.assertRaisesRegex(InputError, 'already exists'):
                    create_package('rom', 'bios', output)
                with self.assertRaisesRegex(InputError, 'ending in .nds'):
                    create_package('rom', 'bios', output.with_suffix('.gba'))
                build.assert_not_called()
            self.assertEqual(output.read_bytes(), b'keep this')

    def test_actionable_filesystem_errors(self):
        self.assertIn('free space', friendly_error(OSError(errno.ENOSPC, 'full')))
        self.assertIn('permissions', friendly_error(PermissionError()))
        self.assertIn('existing file', friendly_error(FileExistsError()))
        self.assertIn('missing', friendly_error(FileNotFoundError()))

    def test_framework_links_resolve_through_current_directory(self):
        bundle = 'GBA DS.app'
        framework = bundle + '/Contents/Frameworks/Python.framework'
        files = {
            framework + '/Python': {'symlink': 'Versions/Current/Python'},
            framework + '/Versions/Current': {'symlink': '3.13'},
            framework + '/Versions/3.13/Python': {'sha256': 'fixture'},
        }
        self.assertEqual(resolve_bundle_link(files, bundle, framework + '/Python', 'Versions/Current/Python'),
                         framework + '/Versions/3.13/Python')
        for target in ('../../../../../outside', 'Current', 'missing', '/outside'):
            with self.subTest(target=target):
                files[framework + '/Versions/Current'] = {'symlink': target}
                with self.assertRaises(ValueError):
                    resolve_bundle_link(files, bundle, framework + '/Python', 'Versions/Current/Python')

    @unittest.skipIf(os.name == 'nt', 'macOS bundle symlinks')
    def test_bundle_zip_preserves_links_and_rejects_escape(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            bundle = base/'GBA DS.app'
            contents = bundle/'Contents'
            (contents/'MacOS').mkdir(parents=True)
            (contents/'MacOS/GBA DS').write_bytes(b'original test executable')
            (contents/'Info.plist').write_text('original test plist')
            link = contents/'current'
            link.symlink_to('MacOS')
            for target, valid in [('MacOS', True), ('../../../outside', False)]:
                link.unlink()
                link.symlink_to(target)
                report = dict(desktop_files=describe_bundle(bundle, base))
                with zipfile.ZipFile(base/'app.zip', 'w') as archive:
                    for path in bundle.rglob('*'):
                        archive_member(archive, path, Path('gba-ds-pack')/path.relative_to(base))
                with zipfile.ZipFile(base/'app.zip') as archive:
                    if valid:
                        validate_desktop_members(archive, report, 'macos-arm64')
                    else:
                        with self.assertRaisesRegex(ValueError, 'symlink'):
                            validate_desktop_members(archive, report, 'macos-arm64')


if __name__ == '__main__':
    unittest.main()
