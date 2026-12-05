"""Native Tk interaction checks; run on a desktop or Linux with xvfb-run."""
from pathlib import Path
import gc
import sys
import tempfile
import time
import tkinter as tk
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'tools'))
from gba_ds_app import PackagerApp
from package_fusion import inspect_package


class WindowTests(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.app = PackagerApp(self.root)
        self.temp = tempfile.TemporaryDirectory(prefix='Desktop test 日本語 ')
        self.folder = Path(self.temp.name)
        self.root.update()

    def tearDown(self):
        self.root.destroy()
        self.app = None
        self.root = None
        # Tcl objects must be finalized on the UI thread, before another worker starts.
        gc.collect()
        self.temp.cleanup()

    def wait(self):
        deadline = time.monotonic() + 15
        while self.app.busy and time.monotonic() < deadline:
            self.root.update()
            time.sleep(0.01)
        self.assertFalse(self.app.busy)

    def test_invalid_selection_recovers_without_enabling_create(self):
        invalid = self.folder/'invalid.gba'
        invalid.write_bytes(b'Original test fixture')
        self.app.select_file('rom', invalid)
        self.assertTrue(self.app.busy)
        self.assertTrue(self.app.choose_buttons[0].instate(['disabled']))
        self.wait()
        self.assertTrue(self.app.create_button.instate(['disabled']))
        self.assertFalse(self.app.choose_buttons[0].instate(['disabled']))
        self.assertIn('not a supported game', self.app.message.cget('text'))
        self.app.copy_details()
        self.assertIn('GBA DS', self.root.clipboard_get())
        with patch('gba_ds_app.filedialog.askopenfilename', return_value=''):
            self.app.choose('bios')
        self.assertIsNone(self.app.paths['bios'])

    def test_real_games_through_window(self):
        bios = ROOT/'gba_bios.zip'
        games = [('Metroid Fusion (USA).gba', 'Fusion.nds', 'fusion'),
                 ('Legend of Zelda, The - A Link to the Past & Four Swords (USA).gba', 'Zelda.nds', 'alttp'),
                 ('Pokemon - Emerald Version (USA, Europe).gba', 'Emerald.nds', 'emerald'),
                 ('Metroid - Zero Mission (USA).gba', 'ZeroMission.nds', 'zeromission'),
                 ('Castlevania - Circle of the Moon (USA).gba', 'CircleMoon.nds', 'cotm'),
                 ('Castlevania - Harmony of Dissonance (USA).gba', 'Harmony.nds', 'hod'),
                 ('Castlevania - Aria of Sorrow (USA).gba', 'Aria.nds', 'aos')]
        if not bios.exists() or not all((ROOT/name).exists() for name, _, _ in games):
            self.skipTest('Local game and BIOS inputs required for real GUI packaging')
        for name, filename, key in games:
            with self.subTest(game=key):
                self.app.select_file('rom', ROOT/name)
                self.wait()
                self.app.select_file('bios', bios)
                self.wait()
                self.assertFalse(self.app.create_button.instate(['disabled']))
                with patch('gba_ds_app.filedialog.asksaveasfilename', return_value=''):
                    self.app.create()
                self.assertFalse(self.app.busy)
                output = self.folder/filename
                with patch('gba_ds_app.filedialog.asksaveasfilename', return_value=str(output)):
                    self.app.create()
                self.wait()
                self.assertEqual(self.app.output, output, self.app.diagnostics)
                self.assertEqual(inspect_package(output, profile=None)['game'], key)
                self.assertIn('contain your saves', self.app.next_steps.cget('text'))
                self.assertIn('_'+key, self.app.next_steps.cget('text'))
                self.assertIn('17 MiB' if key == 'emerald' else '9 MiB', self.app.next_steps.cget('text'))
                self.assertFalse(output.with_suffix('.manifest.json').exists())
                before = output.read_bytes()
                with patch('gba_ds_app.filedialog.asksaveasfilename', return_value=str(output)), \
                        patch('gba_ds_app.messagebox.showinfo') as info:
                    self.app.create()
                    info.assert_called_once()
                self.assertEqual(output.read_bytes(), before)


if __name__ == '__main__':
    unittest.main()
