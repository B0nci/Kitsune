"""Windows UI smoke: construct and close the new diagnostics window; no engine start."""
from pathlib import Path
import sys
import faulthandler
import gc
import tempfile
import time
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import kitsune_launcher as legacy
from kitsune_app import KitsuneApp, ALL_RULES
import user_lists


def validate_archive_recycling():
    import engine_updates
    from win32com.shell import shell, shellcon

    with tempfile.TemporaryDirectory(prefix='Kitsune shell test ') as folder:
        archive = Path(folder) / 'Архив проверки'
        archive.mkdir()
        (archive / 'example.txt').write_text('fixture')
        operation = shell.SHFileOperation

        def unattended(args):
            owner, action, source, destination, flags = args
            assert action == shellcon.FO_DELETE and source == str(archive)
            assert flags & shellcon.FOF_ALLOWUNDO and flags & shellcon.FOF_WANTNUKEWARNING
            # Suppress prompts only for this temporary test directory.
            flags = (flags | shellcon.FOF_NO_UI) & ~shellcon.FOF_WANTNUKEWARNING
            return operation((owner, action, source, destination, flags))

        with patch.object(shell, 'SHFileOperation', unattended):
            engine_updates._recycle_folder(archive)
        assert not archive.exists() and Path(folder).is_dir()
        print('PASS: Windows shell cleanup of disposable archive')


def validate_engine_log_pipe(root, successful):
    import os
    import subprocess
    import threading
    log = root / f'pipe-test-{successful}.log'
    read_fd, write_fd = os.pipe()
    process = thread = None
    readiness = legacy.EngineReadiness()
    reader = threading.Thread(target=legacy.record_engine_output,
                              args=(os.fdopen(read_fd, 'rb', buffering=0), log, readiness), daemon=True)
    reader.start()
    try:
        with os.fdopen(write_fd, 'wb', buffering=0) as output:
            program = Path(sys.executable)
            script = "import os, sys; sys.stdout.buffer.write(b'x' * 4000000 + b'\\n'); "
            if successful:
                script += "print('KITSUNE_READY_V1 ' + os.environ['KITSUNE_READY_TOKEN'], flush=True)"
            else:
                script += "sys.exit(1)"
            command = subprocess.list2cmdline([str(program), '-c', script])
            environment = os.environ.copy()
            environment['KITSUNE_READY_TOKEN'] = readiness.token
            process, thread, _, _ = legacy.create_logged_process(
                program, command, root, environment, output
            )
            legacy.win32process.ResumeThread(thread)
        reader.join(timeout=8)
        assert not reader.is_alive(), 'Output pipe did not reach EOF'
        import win32event
        assert win32event.WaitForSingleObject(process, 3000) == win32event.WAIT_OBJECT_0
        assert legacy.win32process.GetExitCodeProcess(process) == (0 if successful else 1)
        assert (readiness.ready_at is not None) == successful
        assert log.stat().st_size == legacy.ENGINE_LOG_LIMIT
        print('PASS: child output is drained through the Windows pipe and the log is capped')
    finally:
        if thread is not None:
            thread.Close()
        if process is not None:
            if legacy.win32process.GetExitCodeProcess(process) == 259:
                legacy.win32process.TerminateProcess(process, 1)
            process.Close()


def main():
    faulthandler.dump_traceback_later(25, repeat=True)
    legacy.ctk.set_appearance_mode('dark')
    legacy.ctk.set_default_color_theme('dark-blue')
    with tempfile.TemporaryDirectory(prefix='Kitsune UI lists ') as directory:
        original = legacy.LOG_DIR
        legacy.LOG_DIR = Path(directory)
        try:
            for successful in (True, False):
                validate_engine_log_pipe(Path(directory), successful)
            validate()
        finally:
            legacy.LOG_DIR = original



class FakeProcessGroup:
    """A controlled stand-in for the Windows Job Object, never starts a process."""
    def __init__(self):
        self.job = None
        self.running = False
        self.fail_next = False
        self.starts = []

    def start(self, bat):
        assert self.job is None
        self.starts.append((bat.name, user_lists.effective_entries(legacy.LOG_DIR, bat.name)))
        if self.fail_next:
            self.fail_next = False
            raise RuntimeError('Simulated engine startup failure')
        self.job = object()
        self.running = True

    def request_stop(self):
        return False

    def terminate(self):
        self.running = False

    def is_ready(self, deadline):
        return bool(self.pids())

    def pids(self):
        return [4242] if self.running else []

    def target_info(self, pids):
        return ('winws2.exe', 4242) if pids else None

    def close(self):
        self.job = None
        self.running = False

    def failure_message(self, fallback):
        return fallback


def validate_restart(app, first, second):
    state = legacy.State
    real_group = app.group
    fake = FakeProcessGroup()
    app.group = fake
    app.preferences = legacy.StrategyPreferences(Path(legacy.LOG_DIR) / 'test-preferences.json')
    try:
        with patch.object(legacy, 'SWITCH_PAUSE', 0), \
                patch.object(legacy, 'validate_engine', return_value=None), \
                patch.object(legacy, 'external_conflicts', return_value=[]):
            app.launch(Path(first))
            app.monitor()
            assert app.app_state is state.ACTIVE

            app.rules_entry.insert(0, 'new.example')
            app.apply_user_addresses()
            assert app.app_state is state.STOPPING and app.pending == Path(first)
            app.monitor()
            assert app.app_state is state.STOPPING and app.group.job is None
            app.monitor()
            assert app.app_state is state.STARTING
            app.monitor()
            assert app.app_state is state.ACTIVE and app.rules_apply is not None
            app.active_since -= legacy.DLL_RETRY_WINDOW
            app.monitor()
            assert app.app_state is state.ACTIVE and app.rules_apply is None
            assert ('domain', 'new.example') in fake.starts[-1][1]

            # Saving an inactive strategy must not restart the active engine.
            count = len(fake.starts)
            app.change_rules_scope(second)
            app.rules_entry.insert(0, 'other.example')
            app.apply_user_addresses()
            assert app.app_state is state.ACTIVE and len(fake.starts) == count
            app.change_rules_scope(ALL_RULES)

            # A failed start must restore the previous list and schedule one retry.
            previous = user_lists.load(legacy.LOG_DIR)
            fake.fail_next = True
            app.rules_entry.insert(0, 'failed.example')
            app.apply_user_addresses()
            app.monitor()
            app.monitor()
            assert app.app_state is state.ERROR and app.rules_apply is None
            assert user_lists.load(legacy.LOG_DIR) == previous
            assert app.rules_recovery_after is not None
            assert 'failed.example' not in app.rules_text()
            app.cancel_rules_recovery()
            app.recover_user_addresses(first)
            app.monitor()
            assert app.app_state is state.ACTIVE
            assert ('domain', 'failed.example') not in fake.starts[-1][1]
            assert ('domain', 'other.example') not in fake.starts[-1][1]

            # Manual stop during a scheduled rollback recovery must cancel it.
            fake.fail_next = True
            app.rules_entry.insert(0, 'fail-again.example')
            app.apply_user_addresses()
            app.monitor()
            app.monitor()
            assert app.app_state is state.ERROR and app.rules_recovery_after is not None
            app.stop_bat()
            assert app.rules_recovery_after is None and app.app_state is state.IDLE
            assert user_lists.load(legacy.LOG_DIR) == previous
            print('PASS: active restart, inactive scope, automatic rollback, recovery and manual cancel')
    finally:
        app.cancel_rules_recovery()
        fake.close()
        app.group = real_group
        app.pending = app.current_preset = app.target = app.active_since = None
        app.rules_apply = None
        app.set_state(state.IDLE)



def validate_duplicates(app):
    app.rules_search.insert(0, 'youtube.com')
    app.find_user_address()
    assert 'list-google.txt' in app.rules_status.cget('text')
    assert not app.rules_text()
    app.rules_search.delete(0, 'end')
    app.rules_search.insert(0, '192.0.2.7')
    app.find_user_address()
    assert 'ipset-all.txt' in app.rules_status.cget('text')

    app.rules_entry.insert(0, 'https://youtube.com/watch')
    with patch('kitsune_app.messagebox.askyesno', return_value=False) as prompt:
        app.add_user_address()
        assert 'list-google.txt' in prompt.call_args.args[1]
    assert not app.rules_text() and not user_lists.load(legacy.LOG_DIR)

    # Direct save, without the add button, must warn too.
    app.rules_entry.insert(0, 'youtube.com')
    with patch('kitsune_app.messagebox.askyesno', return_value=False) as prompt:
        app.apply_user_addresses()
        assert prompt.called
    assert not user_lists.load(legacy.LOG_DIR)
    app.rules_entry.delete(0, 'end')

    # An intentional override may be saved after one confirmation.
    app.rules_entry.insert(0, 'youtube.com')
    with patch('kitsune_app.messagebox.askyesno', return_value=True) as prompt:
        app.add_user_address()
        assert prompt.called
    with patch('kitsune_app.messagebox.askyesno', side_effect=AssertionError('Repeated prompt')):
        app.apply_user_addresses()
    assert user_lists.load(legacy.LOG_DIR) == [('domain', 'youtube.com')]
    app.show_rules([])
    app.apply_user_addresses()
    assert not user_lists.load(legacy.LOG_DIR)
    app.rules_search.delete(0, 'end')
    print('PASS: base list and CIDR search, duplicate warning, cancellation and intentional override')



def wait_for_ui(app, complete):
    deadline = time.monotonic() + 8
    while not complete() and time.monotonic() < deadline:
        app.update()
        time.sleep(0.01)
    if not complete():
        faulthandler.dump_traceback()


def wait_address_page(app):
    wait_for_ui(app, lambda: app.address_view_total is not None)
    assert app.address_view_total is not None, app.address_view_status.cget('text')


def native_window_icon(dialog):
    """Read the actual Win32 title-bar icon, not Tk's bitmap-name property."""
    import ctypes
    from ctypes import wintypes

    class IconInfo(ctypes.Structure):
        _fields_ = [('icon', wintypes.BOOL), ('x', wintypes.DWORD), ('y', wintypes.DWORD),
                    ('mask', wintypes.HBITMAP), ('color', wintypes.HBITMAP)]

    class Bitmap(ctypes.Structure):
        _fields_ = [('kind', wintypes.LONG), ('width', wintypes.LONG),
                    ('height', wintypes.LONG), ('stride', wintypes.LONG),
                    ('planes', wintypes.WORD), ('bpp', wintypes.WORD),
                    ('bits', ctypes.c_void_p)]

    user32, gdi32 = ctypes.windll.user32, ctypes.windll.gdi32
    user32.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    user32.SendMessageW.restype = wintypes.LPARAM
    user32.GetIconInfo.argtypes = [wintypes.HICON, ctypes.POINTER(IconInfo)]
    user32.GetIconInfo.restype = wintypes.BOOL
    gdi32.GetObjectW.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p]
    gdi32.GetObjectW.restype = ctypes.c_int
    gdi32.GetBitmapBits.argtypes = [wintypes.HBITMAP, wintypes.LONG, ctypes.c_void_p]
    gdi32.GetBitmapBits.restype = wintypes.LONG
    gdi32.DeleteObject.argtypes = [wintypes.HANDLE]
    gdi32.DeleteObject.restype = wintypes.BOOL

    def pixels(handle):
        if not handle:
            return None
        bitmap = Bitmap()
        assert gdi32.GetObjectW(handle, ctypes.sizeof(bitmap), ctypes.byref(bitmap))
        size = bitmap.stride * bitmap.height
        data = ctypes.create_string_buffer(size)
        assert gdi32.GetBitmapBits(handle, size, data) == size
        return bitmap.width, bitmap.height, bitmap.bpp, data.raw

    hwnd = int(str(dialog.tk.call('wm', 'frame', dialog._w)), 0)
    # WM_GETICON: ICON_SMALL is the title-bar image; ICON_BIG is the fallback.
    for kind in (0, 1, 2):
        icon = user32.SendMessageW(hwnd, 0x007F, kind, 0)
        if icon:
            info = IconInfo()
            assert user32.GetIconInfo(icon, ctypes.byref(info))
            try:
                return kind, pixels(info.mask), pixels(info.color)
            finally:
                for bitmap in (info.mask, info.color):
                    if bitmap:
                        gdi32.DeleteObject(bitmap)
    raise AssertionError(f'No native window icon: {dialog.title()}')


def validate_icons(app, *dialogs):
    # Wait longer than the CustomTkinter default-icon callback and our restore.
    deadline = time.monotonic() + 0.6
    while time.monotonic() < deadline:
        app.update()
        time.sleep(0.02)
    assert app.icon_file.is_file()
    expected = native_window_icon(app)
    for dialog in dialogs:
        assert app.alive(dialog)
        assert native_window_icon(dialog) == expected, dialog.title()


def validate_dialog_fade(app):
    previous = app.preferences.settings["animations"]
    dialogs = []
    try:
        for enabled in (True, False):
            app.preferences.settings["animations"] = enabled
            dialog = app.window("Kitsune — animation test", "240x100")
            dialogs.append(dialog)
            app.update_idletasks()
            initial = float(dialog.attributes("-alpha"))
            if enabled:
                assert initial < 0.95, initial
            else:
                assert initial == 1.0, initial
            deadline = time.monotonic() + 1.5
            opacity = initial
            while opacity < 1.0 and time.monotonic() < deadline:
                app.update()
                time.sleep(0.02)
                opacity = float(dialog.attributes("-alpha"))
            assert opacity == 1.0, opacity
            dialog.destroy()
        print("PASS: animated dialog becomes fully opaque; disabled animation opens immediately")
    finally:
        app.preferences.settings["animations"] = previous
        for dialog in dialogs:
            if app.alive(dialog):
                dialog.destroy()


def validate_address_view(app):
    app.open_address_view()
    wait_address_page(app)
    validate_icons(app, app.address_view_dialog)
    assert app.alive(app.address_view_dialog)
    assert len(app.address_view_table.get_children()) == 300
    app.address_view_source.set('list-google.txt')
    app.queue_address_view(0)
    wait_address_page(app)
    assert app.address_view_total == 651
    first = app.address_view_table.item(app.address_view_table.get_children()[0], 'values')
    assert first[:2] == ('youtube.com', 'list-google.txt')
    app.change_address_page(1)
    wait_address_page(app)
    assert app.address_view_offset == 300
    assert len(app.address_view_table.get_children()) == 300
    app.change_address_page(1)
    wait_address_page(app)
    assert app.address_view_offset == 600
    assert len(app.address_view_table.get_children()) == 51

    app.address_view_filter.insert(0, 'bulk-')
    app.queue_address_view(220)
    app.address_view_filter.delete(0, 'end')
    app.address_view_filter.insert(0, 'youtube')
    app.queue_address_view(0)
    wait_address_page(app)
    assert app.address_view_total == 1 and app.address_view_offset == 0
    values = app.address_view_table.item(app.address_view_table.get_children()[0], 'values')
    assert values[:2] == ('youtube.com', 'list-google.txt')
    app.close_address_view()
    assert app.address_view_dialog is None
    print('PASS: all addresses window, 300-row pagination, live filter, source labels and close')


def validate_first_start_report(app):
    root = Path(legacy.LOG_DIR)
    preferences = root / 'missing-preferences.json'
    launcher_log = root / 'first-launcher.log'
    engine_log = root / 'first-engine.log'
    report = root / 'first-report.txt'
    with patch.object(legacy.logger, 'info') as info, patch.object(legacy.logger, 'warning') as warning:
        prefs = legacy.StrategyPreferences(preferences)
        assert prefs.settings == legacy.DEFAULT_SETTINGS
        assert not preferences.exists()
        info.assert_called_once_with("Preferences file not found; using defaults")
        warning.assert_not_called()
    with patch.object(legacy, 'LOG_PATH', launcher_log), \
            patch.object(legacy, 'ENGINE_LOG_PATH', engine_log), \
            patch.object(legacy.messagebox, 'askokcancel', return_value=True) as confirm, \
            patch.object(legacy.messagebox, 'showinfo'), \
            patch.object(legacy.filedialog, 'asksaveasfilename', return_value=str(report)):
        for engine_exists, expected in ((False, '(файл отсутствует)'), (True, '(журнал пуст)')):
            if engine_exists:
                engine_log.touch()
            app.open_diagnostics()
            gc.collect()
            app.save_diagnostic_report()
            assert app.report_busy and app.full_report_button.cget('state') == 'disabled'
            wait_for_ui(app, lambda: not app.report_busy)
            assert not app.report_busy and app.share_report_button.cget('state') == 'normal'
            contents = report.read_text(encoding='utf-8-sig')
            assert 'IP-адреса' in contents
            assert '=== Последние запуски движка ===\n(нет записей о запусках)' in contents
            assert f'=== {engine_log.name} ===\n{expected}' in contents
            assert 'IP-адреса' in confirm.call_args.args[1]
    app.close_simple_dialog('diagnostic_dialog')


def validate():
    app = KitsuneApp()
    assert app.title() == legacy.APP_TITLE == f"Kitsune — v{legacy.VERSION}"
    original_engine = legacy.BASE_DIR
    fixture = Path(legacy.LOG_DIR) / 'lookup-fixture'
    lists = fixture / 'lists'
    lists.mkdir(parents=True)
    for name in ('list-general.txt', 'list-exclude.txt', 'ipset-exclude.txt'):
        (lists / name).write_text('', encoding='utf-8')
    (lists / 'list-google.txt').write_text('youtube.com\n' + ''.join(f'bulk-{i}.example\n' for i in range(650)), encoding='utf-8')
    (lists / 'ipset-all.txt').write_text('192.0.2.0/24\n', encoding='utf-8')
    legacy.BASE_DIR = fixture
    try:
        app.update_idletasks()
        validate_first_start_report(app)
        validate_dialog_fade(app)
        legacy.BASE_DIR = original_engine
        app.open_strategy_picker()
        validate_icons(app, app.strategy_dialog)
        app.close_strategy_picker()
        app.open_engine_settings()
        validate_icons(app, app.engine_settings_dialog)
        app.close_simple_dialog('engine_settings_dialog')
        legacy.BASE_DIR = fixture
        app.open_settings()
        app.open_user_lists()
        app.update_idletasks()
        validate_icons(app, app, app.settings_dialog, app.user_lists_dialog)
        validate_duplicates(app)
        gc.collect()  # Finalize the previously closed Tk dialogs on the UI thread.
        validate_address_view(app)
        app.rules_entry.insert(0, 'example.com')
        app.add_user_address()
        assert 'example.com' in app.rules_text()
        app.rules_search.insert(0, 'example.com')
        app.find_user_address()
        assert 'Найдено' in app.rules_status.cget('text')
        app.apply_user_addresses()
        assert user_lists.load(legacy.LOG_DIR) == [('domain', 'example.com')]
        first, second = list(legacy.STRATEGY_COMMANDS)[:2]
        app.change_rules_scope(first)
        assert not app.rules_text()
        # Save directly from input without requiring a second button press.
        app.rules_entry.insert(0, 'only-first.example')
        app.apply_user_addresses()
        assert app.group.job is None
        assert user_lists.effective_entries(legacy.LOG_DIR, first) == [
            ('domain', 'example.com'), ('domain', 'only-first.example')]
        app.change_rules_scope(second)
        assert not app.rules_text()
        app.change_rules_scope(ALL_RULES)
        assert app.rules_text().strip() == 'example.com'
        validate_restart(app, first, second)
        app.close_simple_dialog('user_lists_dialog')
        app.close_simple_dialog('settings_dialog')
        app.open_diagnostics()
        app.open_advanced()
        app.update_idletasks()
        validate_icons(app, app.diagnostic_dialog, app.advanced_dialog)
        assert app.service_menu.get() in ('YouTube', 'Discord', 'Игры (Steam)')
        assert app.group.job is None
        app.open_game_diagnostics()
        app.update_idletasks()
        validate_icons(app, app.game_dialog)
        assert app.game_stop is None
        app.close_game_diagnostics()
        assert app.game_dialog is None
        app.close_advanced()
        assert app.advanced_dialog is None
        print('PASS: main, user lists and extended diagnostics UI opened and closed; Kitsune icon retained in child windows')
    finally:
        legacy.BASE_DIR = original_engine
        app.destroy_app()


if __name__ == '__main__':
    validate_archive_recycling()
    main()
