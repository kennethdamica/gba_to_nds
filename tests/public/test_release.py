"""Release guards use original fixtures, never a game ROM or compiled runtime."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'tools'))
from check_release import check_archives, check_tag, PLATFORMS
from fusion_pack import VERSION
from desktop_release import desktop_name
from build_packager import source_revision


class ReleaseTests(unittest.TestCase):
    def test_cross_build_provenance_does_not_require_guest_git(self):
        commit = 'abc12345' * 5
        with patch('build_packager.subprocess.check_output', side_effect=FileNotFoundError):
            self.assertEqual(source_revision(commit, 'dirty'), (commit, True))
            self.assertEqual(source_revision(commit, 'clean'), (commit, False))
            for incomplete in ((commit, None), (None, 'clean'), ('short', 'dirty')):
                with self.subTest(values=incomplete), self.assertRaises(ValueError):
                    source_revision(*incomplete)

    def fixture(self, folder, change=None):
        lock = json.loads((ROOT/'release/packager/runtime-lock.json').read_text())
        for platform in PLATFORMS:
            executable = 'gba-ds-pack.exe' if platform.startswith('windows') else 'gba-ds-pack'
            binary = b'Original release-audit test fixture.'
            report = dict(version=VERSION, platform=platform, executable_bytes=len(binary),
                          executable_sha256=hashlib.sha256(binary).hexdigest(), runtime_lock=lock,
                          git_commit='test-commit', git_dirty=False, runtimes={key: dict(rom_sha256=value['template_sha256'])
                                                            for key, value in lock['games'].items()})
            entries = {executable: binary, 'README.txt': b'Fixture',
                       'THIRD_PARTY_NOTICES.txt': b'Fixture', 'licenses/Python-LICENSE.txt': b'Fixture'}
            bundle = desktop_name(platform)
            desktop = {bundle: binary} if platform.startswith('windows') else {
                bundle+'/Contents/MacOS/GBA DS': binary, bundle+'/Contents/Info.plist': b'Fixture plist'}
            entries.update(desktop)
            report['desktop_files'] = {name: dict(sha256=hashlib.sha256(data).hexdigest(), bytes=len(data))
                                       for name, data in desktop.items()}
            entries.update({'licenses/'+p.name: p.read_bytes() for p in (ROOT/'licenses').glob('*.txt')})
            if change:
                change(entries, report)
            entries['build.json'] = json.dumps(report).encode()
            with zipfile.ZipFile(folder/f'gba-ds-pack-{VERSION}-{platform}-preview.zip', 'w') as archive:
                for name, content in entries.items():
                    archive.writestr('gba-ds-pack/'+name, content)

    def test_tag_must_match_version(self):
        check_tag('v'+VERSION)
        for tag in ('v999.0.0', 'main', VERSION, 'v'+VERSION+'-unexpected', 'v'+VERSION+'\n'):
            with self.subTest(tag=tag), self.assertRaises(ValueError):
                check_tag(tag)

    def test_valid_assets_and_commit(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory); self.fixture(folder)
            sums = check_archives(folder, expected_commit='test-commit')
            self.assertEqual(len(sums.splitlines()), 2)
            with self.assertRaisesRegex(ValueError, 'another commit'):
                check_archives(folder, expected_commit='other-commit')

    def test_extra_local_payload_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory); self.fixture(folder)
            (folder/'private.nds').write_bytes(b'Original fixture')
            with self.assertRaisesRegex(ValueError, 'exactly the two'):
                check_archives(folder)

    def test_archive_members_and_provenance(self):
        changes = [
            lambda entries, report: entries.update({'rom.gba': b'Original fixture'}),
            lambda entries, report: entries.update({'../escape.txt': b'Original fixture'}),
            lambda entries, report: entries.update({'licenses/binary.txt': b'\0bad'}),
            lambda entries, report: entries.pop('licenses/Python-LICENSE.txt'),
            lambda entries, report: report.update(executable_sha256='wrong'),
            lambda entries, report: report.update(runtimes={}),
            lambda entries, report: report.update(desktop_files={}),
            lambda entries, report: entries.update({next(iter(report['desktop_files'])): b'changed desktop'}),
            lambda entries, report: entries.update({'GBA DS.app/extra.gba': b'private input'}),
        ]
        for index, change in enumerate(changes):
            with self.subTest(case=index), tempfile.TemporaryDirectory() as directory:
                folder = Path(directory); self.fixture(folder, change)
                with self.assertRaises(ValueError):
                    check_archives(folder)


if __name__ == '__main__':
    unittest.main()
