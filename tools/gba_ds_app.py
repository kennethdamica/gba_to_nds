#!/usr/bin/env python3
"""Double-click desktop app for the GBA DS packager (Tk is bundled at release)."""
import json
import os
from pathlib import Path
import platform
import queue
import subprocess
import sys
import threading
import traceback
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from desktop_packager import GAME_NAMES, create_package, friendly_error, validate_bios, validate_game
from fusion_pack import VERSION


class PackagerApp:
    def __init__(self, root):
        self.root = root
        self.paths = {'rom': None, 'bios': None}
        self.valid = {'rom': False, 'bios': False}
        self.profile = None
        self.output = None
        self.busy = False
        self.events = queue.Queue()
        self.diagnostics = ''
        self.root.title('GBA DS — Create your DS game')
        self.root.geometry('760x740')
        self.root.minsize(700, 700)
        self.root.configure(background='#f3f5f8')
        self.root.protocol('WM_DELETE_WINDOW', self.close)
        self.root.report_callback_exception = self.callback_error
        style = ttk.Style(root)
        style.theme_use('clam')
        family = 'Helvetica' if sys.platform == 'darwin' else 'Segoe UI'
        style.configure('.', font=(family, 12))
        style.configure('TFrame', background='#f3f5f8')
        style.configure('TLabel', background='#f3f5f8', foreground='#233044')
        style.configure('Title.TLabel', font=(family, 25, 'bold'))
        style.configure('Heading.TLabel', font=(family, 13, 'bold'))
        style.configure('Muted.TLabel', foreground='#58677c')
        style.configure('TButton', padding=(14, 9), background='#ffffff', foreground='#233044',
                        bordercolor='#c7d0df', lightcolor='#ffffff', darkcolor='#ffffff')
        style.map('TButton', background=[('active', '#e9eff8')], foreground=[('disabled', '#8591a2')])
        style.configure('Horizontal.TProgressbar', background='#235bba', troughcolor='#e4e9f1',
                        bordercolor='#e4e9f1', lightcolor='#235bba', darkcolor='#235bba', thickness=5)
        style.configure('Create.TButton', background='#235bba', foreground='white', padding=(18, 12))
        style.map('Create.TButton', background=[('disabled', '#dbe1ea'), ('active', '#194b9e')],
                  foreground=[('disabled', '#657389')])
        main = ttk.Frame(root, padding=28)
        main.pack(fill='both', expand=True)
        main.columnconfigure(0, weight=1)
        ttk.Label(main, text='GBA DS', style='Title.TLabel').grid(row=0, sticky='w')
        ttk.Label(main, text='Your GBA adventure. Two DS screens.', style='Heading.TLabel').grid(
            row=1, sticky='w', pady=(6, 8))
        ttk.Label(main, text='Choose your game and BIOS to create a ready-to-copy DS file.\n'
                  'Everything happens on this computer. Your files are never uploaded.',
                  style='Muted.TLabel').grid(row=2, sticky='w', pady=(0, 22))
        self.file_labels = {}
        self.status_labels = {}
        self.choose_buttons = []
        for row, key, title, hint in (
                (3, 'rom', '1   Choose your game', 'Metroid Fusion, Zelda: A Link to the Past, or Pokemon Emerald • USA, revision 0'),
                (4, 'bios', '2   Choose your GBA BIOS', 'Original Game Boy Advance BIOS • 16 KiB .bin file or ZIP')):
            frame = ttk.Frame(main)
            frame.grid(row=row, sticky='ew', pady=(0, 18))
            frame.columnconfigure(0, weight=1)
            ttk.Label(frame, text=title, style='Heading.TLabel').grid(row=0, column=0, sticky='w')
            ttk.Label(frame, text=hint, style='Muted.TLabel', wraplength=640).grid(
                row=1, column=0, columnspan=2, sticky='w', pady=(5, 10))
            value = tk.StringVar(value='No file selected')
            self.file_labels[key] = value
            entry = ttk.Entry(frame, textvariable=value, state='readonly')
            entry.grid(row=2, column=0, sticky='ew', padx=(0, 10), ipady=5)
            button = ttk.Button(frame, text='Choose file…', command=lambda k=key: self.choose(k))
            button.grid(row=2, column=1)
            self.choose_buttons.append(button)
            status = ttk.Label(frame, text='', wraplength=640)
            status.grid(row=3, column=0, columnspan=2, sticky='w', pady=(6, 0))
            self.status_labels[key] = status
        self.create_button = ttk.Button(main, text='3   Create DS file…', style='Create.TButton',
                                        command=self.create, state='disabled')
        self.create_button.grid(row=5, sticky='ew', pady=(0, 10))
        self.progress = ttk.Progressbar(main, mode='indeterminate')
        self.progress.grid(row=6, sticky='ew')
        self.message = ttk.Label(main, text='Select both files to get started.', wraplength=660)
        self.message.grid(row=7, sticky='w', pady=(12, 6))
        self.next_steps = ttk.Label(main, text='You will need a compatible flashcart and its SD card.\n'
                                   'Launching from the DSi internal SD card is not supported.',
                                   style='Muted.TLabel', wraplength=660)
        self.next_steps.grid(row=8, sticky='nw', pady=(0, 10))
        main.rowconfigure(8, weight=1)
        actions = ttk.Frame(main)
        actions.grid(row=9, sticky='ew')
        self.reveal_button = ttk.Button(actions, text='Open containing folder', command=self.reveal, state='disabled')
        self.reveal_button.pack(side='left')
        self.details_button = ttk.Button(actions, text='Copy diagnostic details', command=self.copy_details, state='disabled')
        self.details_button.pack(side='right')
        ttk.Label(main, text=f'Preview {VERSION}  •  Supply your own game and BIOS.', style='Muted.TLabel').grid(
            row=10, sticky='w', pady=(18, 0))
        self.choose_buttons[0].focus_set()
        self.root.after(50, self.poll)

    def set_busy(self, busy):
        self.busy = busy
        for button in self.choose_buttons:
            button.configure(state='disabled' if busy else 'normal')
        self.create_button.configure(state='normal' if not busy and all(self.valid.values()) else 'disabled')
        if busy:
            self.progress.start(12)
        else:
            self.progress.stop()

    def start_job(self, kind, function):
        self.set_busy(True)
        events = self.events

        def run():
            try:
                events.put((kind, function(), None))
            except Exception as error:
                details = traceback.format_exc()
                events.put((kind, None, (error.with_traceback(None), details)))

        threading.Thread(target=run, daemon=True).start()

    def choose(self, key):
        if self.busy:
            return
        types = [('GBA game', '*.gba'), ('All files', '*')] if key == 'rom' else [
            ('GBA BIOS or ZIP', ('*.bin', '*.bios', '*.rom', '*.zip')), ('All files', '*')]
        selected = filedialog.askopenfilename(parent=self.root, title='Choose your game' if key == 'rom'
                                              else 'Choose your GBA BIOS', filetypes=types)
        if selected:
            self.select_file(key, Path(selected))

    def select_file(self, key, path):
        if self.busy:
            return
        self.paths[key] = path
        self.valid[key] = False
        if key == 'rom':
            self.profile = None
        self.file_labels[key].set(str(path))
        self.status_labels[key].configure(text='Checking file…', foreground='#58677c')
        self.message.configure(text='Checking your file…', foreground='#233044')
        self.clear_result()
        self.start_job(key, lambda: validate_game(path) if key == 'rom' else validate_bios(path))

    def clear_result(self):
        self.output = None
        self.reveal_button.configure(state='disabled')
        self.diagnostics = ''
        self.details_button.configure(state='disabled')
        self.next_steps.configure(text='You will need a compatible flashcart and its SD card.\n'
                                  'Launching from the DSi internal SD card is not supported.')

    def create(self):
        if self.busy or not all(self.valid.values()):
            return
        selected = filedialog.asksaveasfilename(
            parent=self.root, title='Save your DS game', initialfile=self.profile.filename,
            defaultextension='.nds', confirmoverwrite=False, filetypes=[('Nintendo DS game', '*.nds')])
        if not selected:
            return
        output = Path(selected)
        # Never offer to replace a package, even if the native dialog did.
        if os.path.lexists(output):
            messagebox.showinfo('Choose a new filename', 'A file already exists here. Choose a different name '
                                'or folder. Your existing file has been kept.', parent=self.root)
            return
        self.clear_result()
        self.message.configure(text='Creating and verifying your DS file…', foreground='#233044')
        rom, bios = self.paths['rom'], self.paths['bios']
        self.start_job('build', lambda: (output, *create_package(rom, bios, output)))

    def poll(self):
        try:
            kind, result, failure = self.events.get_nowait()
        except queue.Empty:
            pass
        else:
            self.set_busy(False)
            if failure:
                error, details = failure
                self.show_error(error, details)
                if kind in self.valid:
                    self.status_labels[kind].configure(text='Please choose another file.', foreground='#a02c32')
            elif kind in self.valid:
                self.valid[kind] = True
                if kind == 'rom':
                    self.profile = result
                label = GAME_NAMES[result.key] + ' — supported USA version' if kind == 'rom' else 'Original GBA BIOS verified'
                self.status_labels[kind].configure(text=label, foreground='#1e704c')
                self.message.configure(text='Ready. Choose where to save your DS file.' if all(self.valid.values())
                                       else 'File verified. Choose the other file to continue.', foreground='#233044')
            else:
                self.output, profile, report = result
                self.message.configure(text=f'Created {self.output.name} — ready for your DS.', foreground='#1e704c')
                free_mib = (profile.rom_bytes + 1024*1024 - 1)//(1024*1024) + 1
                self.next_steps.configure(text=f'Copy it to the top level of your flashcart SD card as {profile.filename}.\n'
                                          f'Leave about {free_mib} MiB extra free for the first launch.\n'
                                          f'Keep your existing {profile.directory} folder and its contents — they contain your saves.')
                self.reveal_button.configure(state='normal')
                self.diagnostics = f'GBA DS {VERSION}\n{platform.platform()}\n' + json.dumps(
                    dict(output=str(self.output), game=profile.key, package_sha256=report['package_sha256']), indent=2)
                self.details_button.configure(state='normal')
            self.set_busy(False)
        self.root.after(50, self.poll)

    def show_error(self, error, details):
        self.message.configure(text=friendly_error(error), foreground='#a02c32')
        self.diagnostics = f'GBA DS {VERSION}\n{platform.platform()}\n{details}\n{getattr(error, "details", "")}'
        self.details_button.configure(state='normal')

    def callback_error(self, kind, value, tb):
        self.show_error(value, ''.join(traceback.format_exception(kind, value, tb)))

    def copy_details(self):
        self.root.clipboard_clear()
        self.root.clipboard_append(self.diagnostics)

    def reveal(self):
        if not self.output:
            return
        try:
            if sys.platform == 'darwin':
                subprocess.Popen(['/usr/bin/open', '-R', str(self.output)])
            elif os.name == 'nt':
                os.startfile(str(self.output.parent))
            else:
                subprocess.Popen(['xdg-open', str(self.output.parent)])
        except OSError as error:
            self.show_error(error, str(error))

    def close(self):
        if self.busy:
            messagebox.showinfo('Please wait', 'A file is being processed. Please wait for it to finish before closing.',
                                parent=self.root)
            return
        self.root.destroy()


def smoke_test(root, app, destination):
    """Native release check: exercise widgets, worker delivery and invalid-input UI."""
    import tempfile
    import time
    temporary = tempfile.TemporaryDirectory(prefix='GBA DS GUI 日本語 ')
    invalid = Path(temporary.name) / 'invalid.gba'
    invalid.write_bytes(b'Original smoke-test fixture')
    app.select_file('rom', invalid)
    deadline = time.monotonic() + 15

    def finish():
        if app.busy and time.monotonic() < deadline:
            root.after(50, finish)
            return
        from fusion_pack import PROFILES, runtime_directory
        checks = dict(window_created=root.winfo_exists() == 1, invalid_input_rejected=not app.valid['rom'],
                      worker_finished=not app.busy, create_disabled=app.create_button.instate(['disabled']),
                      diagnostic_available=bool(app.diagnostics),
                      runtimes_present=all((runtime_directory(p) / 'sdcard' / p.template).is_file()
                                           for p in PROFILES.values()))
        Path(destination).write_text(json.dumps(dict(checks=checks, passed=all(checks.values())), indent=2), encoding='utf-8')
        temporary.cleanup()
        root.destroy()

    root.after(50, finish)


def main():
    root = tk.Tk()
    app = PackagerApp(root)
    if len(sys.argv) == 3 and sys.argv[1] == '--smoke-test':
        root.after(100, lambda: smoke_test(root, app, sys.argv[2]))
    root.mainloop()


if __name__ == '__main__':
    main()
