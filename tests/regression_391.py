"""Regression checks using mocked UI, Windows processes and temporary local files.
Run from the root with python -X utf8 tests/regression_391.py.
"""
from pathlib import Path
import contextlib
import hashlib
import json
import os
import queue
import sys
import tempfile
import zipfile
from types import SimpleNamespace
from unittest.mock import Mock, patch

if not __debug__:
    raise RuntimeError("Run without -O")
ROOT = Path.cwd()
assert (ROOT / 'kitsune_app.py').is_file(), "Run in Kitsune source root"
sys.path[:0] = [str(ROOT), str(ROOT / 'tests')]
import engine_core as core
import engine_updates as updates
import runtime_features as runtime
import user_lists as rules
from test_engine_updates import EngineUpdateTests
from app_version import VERSION

# No actual Windows, network or graphics calls. Load the project's real classes.
tk = SimpleNamespace(messagebox=Mock(), filedialog=Mock(), ttk=Mock())
stubs = dict(customtkinter=SimpleNamespace(CTk=object), tkinter=tk, psutil=Mock(),
             win32api=Mock(), win32job=Mock(), win32process=Mock(), pystray=None,
             PIL=SimpleNamespace(Image=Mock(), ImageTk=Mock(), ImageOps=Mock()))
with patch.dict(sys.modules, stubs):
    import kitsune_app as ui
    import kitsune_launcher as base
State = base.State
cases = []

def case(f):
    cases.append(f)
    return f

def fixture(folder, label=b'v1'):
    # Uses the public test fixture only, deliberately non-executable files.
    EngineUpdateTests().fixture(folder, label)
    updates.write_engine_integrity(folder)

def prepare_update(root, label=b'v2'):
    source = root / label.decode()
    archive = source.with_suffix('.zip')
    EngineUpdateTests().fixture(source, label)
    with zipfile.ZipFile(archive, 'w') as z:
        for path in source.rglob('*'):
            z.write(path, path.relative_to(source))
    return archive, hashlib.sha256(archive.read_bytes()).hexdigest()

def caught(f, *args):
    try:
        f(*args)
    except (OSError, ValueError) as error:
        return str(error)
    return ''

@case
def updates_in_a_row(root):
    fixture(root / 'engine')
    updates.install_update(root, *prepare_update(root))
    next_zip = prepare_update(root, b'v3')
    current = root / 'engine/bin/test.bin'
    updates.install_update(root, *next_zip)
    assert current.read_bytes() == b'v3'
    updates.rollback(root)
    assert current.read_bytes() == b'v2'
    updates.install_update(root, *next_zip)
    assert current.read_bytes() == b'v3'
    return False, "Две установки, откат и обновление"

@case
def archive_cleanup_and_rollback(root):
    fixture(root / 'engine')
    updates.install_update(root, *prepare_update(root))
    updates.install_update(root, *prepare_update(root, b'v3'))
    archive, = root.glob('.kitsune-engine-archive-*')
    identity = updates.archive_identity(root, archive)
    alternate = root / 'engine' / '..' / archive.name
    assert os.path.samestat(updates.archive_identity(root, alternate), identity)
    started = (root / "engine").stat()
    fixture(root / 'other' / archive.name)
    for path in (root / 'engine', root / '.kitsune-engine-previous', root / '.kitsune-engine-swap',
                 root / 'other' / archive.name, root / '.kitsune-engine-archive-manual'):
        assert caught(updates.archive_identity, root, path)
    with patch.object(updates, '_recycle_folder', side_effect=lambda path: path.rename(root / 'trash')) as recycle:
        assert caught(updates.recycle_archive, root, archive, identity, None)
        assert caught(updates.recycle_archive, root, archive, identity, (root / '.kitsune-engine-previous').stat())
        swap = root / '.kitsune-engine-swap'
        swap.mkdir()
        assert caught(updates.recycle_archive, root, archive, identity, started)
        swap.rmdir()
        blob = root / '.kitsune-engine-previous/bin/test.bin'
        original = blob.read_bytes()
        blob.write_bytes(b'changed')
        assert caught(updates.recycle_archive, root, archive, identity, started)
        blob.write_bytes(original)
        archive.rename(root / 'saved')
        fixture(archive)
        assert caught(updates.recycle_archive, root, archive, identity, started)
        archive.rename(root / 'replacement')
        (root / 'saved').rename(archive)
        recycle.assert_not_called()
        updates.recycle_archive(root, archive, identity, started)
        recycle.assert_called_once_with(archive.resolve())
    assert (root / 'engine/bin/test.bin').read_bytes() == b'v3'
    updates.rollback(root)
    assert (root / 'engine/bin/test.bin').read_bytes() == b'v2'
    return False, 'Очистка после двух обновлений сохраняет рабочий откат'


@case
def archive_confirmation(root):
    archive = root / ('.kitsune-engine-archive-' + 'a' * 32)
    fixture(archive)
    app = Mock()
    app.can_change_engine.return_value = True
    with patch.object(base, 'APP_DIR', root), patch.object(ui.filedialog, 'askdirectory', return_value=str(archive)), \
            patch.object(ui.messagebox, 'askyesno', return_value=False) as confirm:
        app.started_engine = None
        ui.KitsuneApp.request_archive_cleanup(app)
        confirm.assert_not_called()
        app.started_engine = root.stat()
        ui.KitsuneApp.request_archive_cleanup(app)
        assert confirm.call_args.kwargs['default'] == 'no'
        app.run_engine_operation.assert_not_called()
        confirm.return_value = True
        app.can_change_engine.side_effect = [True, False]
        ui.KitsuneApp.request_archive_cleanup(app)
        app.run_engine_operation.assert_not_called()
        app.can_change_engine.side_effect = None
        ui.KitsuneApp.request_archive_cleanup(app)
        app.run_engine_operation.assert_called_once()
    return False, 'Очистка требует согласия и повторной проверки состояния'


@case
def interrupted_rotation(root):
    fixture(root / 'engine')
    updates.install_update(root, *prepare_update(root))
    archive = prepare_update(root, b'v3')
    rename = Path.rename
    def fail(source, target):
        if source.name == 'candidate':
            raise PermissionError('synthetic rename failure')
        return rename(source, target)
    with patch.object(Path, 'rename', fail):
        assert caught(updates.install_update, root, *archive)
    assert (root / 'engine/bin/test.bin').read_bytes() == b'v2'
    assert (root / '.kitsune-engine-previous/bin/test.bin').read_bytes() == b'v1'
    return False, "Ошибка при замене, обе версии на месте"

@case
def backup_bom_roundtrip(root):
    p = root / rules.RULES_NAME
    p.write_text('sample.example\n', encoding='utf-8-sig')
    assert rules.load(root) == [('domain', 'sample.example')]
    dst = root / 'backup.json'
    files = {'user_rules': p}
    runtime.backup_settings(dst, files)
    err = caught(runtime.restore_settings, dst, files)
    return bool(err), f"текстовый список с BOM читается, ошибка восстановления = {bool(err)}"

@case
def backup_absence(root):
    path = root / 'user-rules.txt'
    dst = root / 'backup.json'
    files = {'user_rules': path}
    runtime.backup_settings(dst, files)
    rules.save(root, rules.parse('later.example'))
    runtime.restore_settings(dst, files)
    return bool(rules.load(root)), f"после возврата к чистому профилю остались {rules.load(root)}"

@case
def two_config_files(root):
    (root / 'utils').mkdir()
    core.save_config(root, 'disabled', '1000', '2000', 'disabled')
    before = core.load_config(root)
    original = core.atomic_write
    def write(path, data):
        if path.name == 'youtube_ws.enabled':
            raise PermissionError('synthetic second write failure')
        original(path, data)
    with patch.object(core, 'atomic_write', write):
        err = caught(core.save_config, root, 'tcp', '3000', '4000', core.WS_MODES[1])
    assert err
    after = core.load_config(root)
    return after != before, f"ошибка второго сохранения — {before} -> {after}"

@case
def legacy_recovery(root):
    # A supported earlier install without a manifest specifically keeps this compatibility path.
    old = root / '.kitsune-engine-previous'
    EngineUpdateTests().fixture(old, b'old')
    msg = updates.recover_interrupted_update(root)
    assert msg
    return False, f"контроль совместимости — восстановлена старая копия без манифеста, хеши доступны = {updates.verify_engine_integrity(root/'engine')}"

@case
def config_roundtrip_encoding(root):
    cfg = root/'utils'
    cfg.mkdir()
    p = cfg/'game_filter.enabled'
    p.write_bytes('; комментарий\r\nmode=tcp\r\n'.encode('cp1251'))
    assert core.load_config(root)['game_mode'] == 'tcp'
    err = caught(runtime.backup_settings, root/'backup.json', {'game_filter': p})
    if not err:
        p.unlink()
        runtime.restore_settings(root/'backup.json', {'game_filter': p})
        assert core.load_config(root)['game_mode'] == 'tcp'
        assert 'комментарий' in p.read_text(encoding='utf-8')
    return bool(err), f"конфиг CP1251 читается движком, создание копии — {err!r}"

@case
def uninstall_coverage(root):
    iss = (ROOT / 'Kitsune_Setup.iss').read_text(encoding='utf-8-sig')
    names = ['preferences.json', 'profiles.json', 'service-history.json', 'launcher.log', 'engine.log',
             rules.RULES_NAME, rules.PROFILES_NAME, rules.DOMAINS_NAME, rules.IPS_NAME]
    handler = iss.split('procedure CurUninstallStepChanged',1)[1]
    omitted = [n for n in names if ("DeleteFile(SettingsDir + '\\"+n+"')") not in handler]
    return bool(omitted), f"статическая проверка явных удалений в обработчике Inno — пропущены {omitted}"

@case
def summary_privacy(root):
    log1, log2, out = [root/n for n in ('launcher.log', 'engine.log', 'share.txt')]
    log1.write_text('2026-01-02 12:00:00,000 | INFO | State: ERROR | hidden.example 192.0.2.1\n', encoding='utf-8')
    log2.write_text('--- 2026-01-02T12:00:00 | sample.bat ---\nprivate.example\n', encoding='utf-8')
    runtime.save_diagnostic_report(out, 'Kitsune', log1, log2, share=True)
    s = out.read_text(encoding='utf-8-sig')
    assert '12:00:00' in s and 'Ошибка' in s
    return any(x in s for x in ['sample.bat', '.example', '192.0.2.1']), 'контроль сокращённого отчёта, имя стратегии, домены и IP из тестовых журналов исключены'

class SimulatedGroup:
    def __init__(self):
        self.job = None
        self.code = None
        self.starts = []
    def start(self, bat):
        assert self.job is None
        self.job = object()
        self.code = None
        self.starts.append(bat.name)
    def is_ready(self, deadline):
        return bool(self.pids())

    def pids(self):
        return [4242] if self.job is not None and self.code is None else []
    def target_info(self, pids):
        return ('winws2.exe', 4242) if pids else None
    def close(self):
        self.job = None
    def terminate(self):
        self.code = 0
    def failure_message(self, fallback):
        return fallback
    def exit_code(self):
        return self.code

@contextlib.contextmanager
def app_scenario(root):
    engine = root / 'engine'
    fixture(engine)
    data = root/'data'
    data.mkdir()
    app = object.__new__(ui.KitsuneApp)
    app.engine_generation = 0
    app.probe_result = ('neutral', '')
    app.diagnostic_dialog = None
    app.service_checks = {}
    app.app_state = State.IDLE
    app.group = SimulatedGroup()
    app.pending = app.current_preset = app.target = app.active_since = app.history_id = None
    app.rules_apply = app.rules_recovery_after = app.retry_after = None
    app.auto_restart = app.engine_operation = app.identity_busy = app.probe_busy = False
    app.closed = app.closing = app.hidden_to_tray = app.dll_retry_used = False
    app.next_conflict_check = app.next_metrics = float('inf')
    app.advanced_dialog = app.user_lists_dialog = app.strategy_dialog = None
    app.rules_scope = None
    app.rules_acknowledged = set()
    app.preferences = base.StrategyPreferences(data/'preferences.json')
    app.state_labels = {}
    app.telemetry,app.update_events,app.identity_events = queue.Queue(),queue.Queue(),queue.Queue()
    for name in ('tray','btn_stop','btn_start','status_name','status_symbol','status_detail',
                 'preset_button','nav_strategies','strategy_count_label','refresh_runtime','after',
                 'animate_accent','service_menu','rules_entry','rules_text','show_rules','rules_message',
                 'confirm_new_rules','refresh_address_view','poll_address_view','journal','result'):
        setattr(app,name,Mock())
    app.service_menu.get.return_value = 'Discord'
    app.rules_entry.get.return_value = ''
    app.rules_text.return_value = 'new.example\n'
    app.confirm_new_rules.return_value = ''
    app.after.return_value = 'timer'
    app.after_cancel = Mock()
    clock = SimpleNamespace(t=100.)
    def tick():
        clock.t += .5
        app.monitor()
    app.tick = tick
    with patch.multiple(base, APP_DIR=root, BASE_DIR=engine, LOG_DIR=data, ENGINE_CONFIG_ERROR='',
                        time=SimpleNamespace(monotonic=lambda: clock.t, time=lambda: clock.t),
                        external_conflicts=lambda *a: []):
        app.presets = app.find_bat_files()
        app.selected_preset = app.presets[0]
        yield app

@case
def early_exit_after_rules_change(root):
    with app_scenario(root) as app:
        rules.save(root/'data', rules.parse('old.example'))
        app.start_bat()
        app.tick()
        assert app.app_state is State.ACTIVE
        app.apply_user_addresses()
        assert app.rules_apply and app.app_state is State.STOPPING
        app.tick()
        app.tick()
        app.tick()
        assert app.app_state is State.ACTIVE
        app.group.code = 0xC0000142
        app.tick()
        assert app.pending is not None and app.app_state is State.STARTING
        app.tick()
        app.tick()
        assert app.dll_retry_used
        app.group.code = 0xC0000142
        app.tick()
        assert app.app_state is State.ERROR
        data = rules.load(root/'data')
        return data != rules.parse('old.example'), f"PID виден один опрос, затем два ранних сбоя DLL — {app.app_state.name}, сохранено {data}, отложенный возврат = {app.rules_recovery_after}"

@case
def early_exit_before_detection(root):
    with app_scenario(root) as app:
        rules.save(root/'data', rules.parse('old.example'))
        app.start_bat()
        app.tick()
        app.apply_user_addresses()
        app.tick()
        app.tick()
        app.group.code = 1
        app.tick()
        assert app.app_state is State.ERROR
        data = rules.load(root/'data')
        return data != rules.parse('old.example') or not app.rules_recovery_after, f"сбой до обнаружения процесса — сохранено {data}, возврат запланирован = {bool(app.rules_recovery_after)}"

@case
def cancel_retry(root):
    with app_scenario(root) as app:
        app.start_bat()
        app.group.code = 0xC0000142
        app.tick()
        assert app.pending is not None and app.app_state is State.STARTING
        stop = app.btn_stop.configure.call_args.kwargs['state']
        tray = app.tray.can_stop
        app.stop_bat()
        return stop!='normal' or not tray or app.current_preset is not None, f"повтор ожидается, кнопка «Стоп» = {stop}, трей = {tray}, программная отмена — {app.app_state.name}, current_preset = {app.current_preset}"

@case
def restore_during_switch(root):
    with app_scenario(root) as app:
        app.start_bat()
        app.tick()
        app.selected_preset = app.presets[1]
        app.start_bat()
        app.tick()
        assert app.pending and not app.group.job
        tk.filedialog.askopenfilename.reset_mock()
        tk.filedialog.askopenfilename.return_value = ''
        app.restore()
        reached = tk.filedialog.askopenfilename.called
        return reached, f"вызов диалога восстановления при ожидающем переключении = {reached}"

@case
def repaired_catalog(root):
    with app_scenario(root) as app:
        # Mirror constructor fallback when preflight fails, then a completed local update.
        (root/'engine/bin/test.bin').unlink()
        err = caught(app.find_bat_files)
        assert err
        app.presets = []
        app.selected_preset = None
        app.set_state(State.ERROR, err)
        updates.install_update(root, *prepare_update(root))
        app.engine_operation = True
        app.update_events.put(('Готово', True))
        app.poll_advanced()
        valid = app.find_bat_files()
        return app.app_state is not State.IDLE or len(app.presets)!=len(valid), f"движок исправен, пересчитано {len(valid)}, в интерфейсе {len(app.presets)}, состояние {app.app_state.name}"

@case
def diagnostic_vs_start_check(root):
    with app_scenario(root):
        # No executable is modified or started. Compare explicit verification with structural preflight.
        (root / 'engine/bin/test.bin').write_bytes(b'changed test resource')
        err = caught(updates.verify_engine_integrity,root/'engine')
        n = base.validate_engine()
        return False, f"граница проверки — явная сверка видит расхождение = {bool(err)}, штатная проверка структуры прошла для {n} ресурса"

@case
def profiles_bom_roundtrip(root):
    p = root / rules.PROFILES_NAME
    p.write_text(json.dumps({'general.bat': 'sample.example\n'}), encoding='utf-8-sig')
    assert rules.load_profiles(root)['general.bat'] == [('domain', 'sample.example')]
    dst = root / 'backup.json'
    files = {'user_strategy_rules': p}
    runtime.backup_settings(dst, files)
    err = caught(runtime.restore_settings, dst, files)
    return bool(err), f"JSON-профиль с UTF-8 BOM читается, восстановление своей копии — {err!r}"

@case
def misleading_service_selection(root):
    with app_scenario(root) as app:
        app.service_profiles = {'Discord': app.presets[1]}
        old = app.selected_preset
        app.start_bat()
        assert app.app_state is State.STARTING
        app.use_service_profile()
        msg = app.result.call_args.args[0]
        return old==app.selected_preset and 'Выбрано' in msg, f"при запуске сообщение «{msg}», выбор остался {app.selected_preset}"

@case
def local_catalog_matrix(root):
    # Rendering only. Does not launch Windows processes, send traffic or interpret commands.
    with app_scenario(root) as app:
        engine = root/'engine'
        rules.save(root/'data',rules.parse('sample.example\n192.0.2.1'))
        count = 0
        for game in core.GAME_MODES:
            for ws in core.WS_MODES:
                core.save_config(engine,game,'12000','12001',ws)
                cfg = core.prepare_config(engine)
                for name in app.presets:
                    text = ui.build_engine_command(name,engine,cfg)
                    assert 0 < len(text) < 32767
                    assert rules.DOMAINS_NAME in text and rules.IPS_NAME in text
                    assert all('%'+key+'%' not in text.lower() for key in cfg)
                    count += 1
        assert count == 384
        return False, f"{count} строк сформировано без запуска, остатков переменных режимов нет, оба пользовательских файла подключены"

def setup_diagnostics(app):
    app.events = queue.Queue()
    app.report_busy = app.probe_running = False
    for name in ('diagnostic_dialog', 'full_report_button', 'share_report_button',
                 'probe_label', 'probe_button', 'refresh_tray_ui', 'refresh_diagnostics'):
        setattr(app, name, Mock())

@case
def late_probe(root):
    with app_scenario(root) as app:
        setup_diagnostics(app)
        app.probe_result = ('info', 'Запрос')
        app.probe_running = True
        app.events.put(('probe_result', (app.engine_generation, 'test.example', ('ok', 'HTTP 200'))))
        app.start_bat()
        app.poll_ui_events()
        assert not app.probe_running and app.probe_result[0] == 'neutral'
        app.events.put(('probe_result', (app.engine_generation, 'test.example', ('ok', 'HTTP 200'))))
        app.poll_ui_events()
        assert app.probe_result[0] == 'ok' and 'test.example' in app.probe_result[1]
        app.tick()
        assert app.probe_result[0] == 'neutral'
    return False, "Устаревший ответ HTTPS отброшен"

@case
def service_context(root):
    with app_scenario(root) as app:
        app.advanced_dialog = Mock()
        app.https_label = Mock()
        app.update_metrics = Mock()
        app.service_generation = app.engine_generation
        app.telemetry.put(('Discord', runtime.ProbeResult(200, 30)))
        app.poll_advanced()
        assert '200' in app.https_label.configure.call_args.kwargs['text']
        app.service_menu.get.return_value = 'YouTube'
        app.refresh_https()
        assert '200' not in app.https_label.configure.call_args.kwargs['text']
        app.service_menu.get.return_value = 'Discord'
        app.start_bat()
        assert 'устарел' in app.https_label.configure.call_args.kwargs['text']
        app.telemetry.put(('Discord', runtime.ProbeResult(201, 30)))
        app.poll_advanced()
        assert '201' not in app.https_label.configure.call_args.kwargs['text']
    return False, "Результат привязан к сервису и состоянию процесса"

@case
def background_export(root):
    import threading
    with app_scenario(root) as app:
        setup_diagnostics(app)
        started, release = threading.Event(), threading.Event()
        def write(*args, **kwargs):
            started.set()
            assert release.wait(5)
            raise PermissionError('synthetic write failure')
        with patch.object(base.filedialog, 'asksaveasfilename', return_value=str(root/'out.txt')), \
                patch.object(runtime, 'save_diagnostic_report', side_effect=write) as writer, \
                patch.object(base.messagebox, 'showerror') as error:
            try:
                app.save_diagnostic_report(share=True)
                assert started.wait(3) and app.report_busy
                app.save_diagnostic_report(share=True)
                assert writer.call_count == 1
                app.diagnostic_dialog = None
            finally:
                release.set()
            event = app.events.get(timeout=5)
            assert event[1][1] == 'synthetic write failure'
            app.events.put(event)
            app.poll_ui_events()
            assert not app.report_busy and error.call_count == 1
    return False, "Фоновый экспорт, защита от дубля и обработка ошибки после закрытия окна"

@case
def startup_timeout_with_live_pid(root):
    with app_scenario(root) as app:
        app.start_bat()
        app.deadline = 0
        app.tick()
        assert app.app_state is State.ERROR and app.group.job is None
        assert app.target is None
    return False, "Появление PID после таймаута не переводит движок в ACTIVE"

@case
def connect_dialog_race(root):
    candidate = root / 'candidate'
    fixture(candidate)
    with app_scenario(root) as app:
        app.settings_dialog = None
        def confirm(*args, **kwargs):
            app.start_bat()
            app.tick()
            return True
        with patch.object(tk.filedialog, 'askdirectory', return_value=str(candidate)), \
                patch.object(tk.messagebox, 'askyesno', side_effect=confirm):
            app.connect_engine()
        assert app.app_state is State.ACTIVE and app.group.job is not None
        assert not (root / 'Kitsune.ini').exists()
    return False, "Смена папки отменяется, если во время диалога запустился движок"

@case
def monitor_failure_closes_owned_job(root):
    with app_scenario(root) as app:
        app.uninstall_path = None
        app.start_bat()
        with patch.object(app.group, 'pids', side_effect=OSError('synthetic polling failure')):
            app.tick()
        assert app.app_state is State.ERROR and app.group.job is None
        assert app.target is None and app.current_preset is None
    return False, "Ошибка опроса освобождает собственный Job Object"

@case
def engine_stops_during_exit_dialog(root):
    with app_scenario(root) as app:
        app.start_bat()
        app.tick()
        def confirm(*args, **kwargs):
            app.group.code = 0
            app.tick()
            return True
        app.destroy_app = Mock()
        with patch.object(tk.messagebox, 'askyesno', side_effect=confirm):
            app.request_exit()
        app.destroy_app.assert_called_once_with()
    return False, "Выход завершён после остановки движка во время подтверждения"

@case
def launch_integrity_before_spawn(root):
    with app_scenario(root) as app:
        (root / 'engine/bin/test.bin').write_bytes(b'synthetic modified resource')
        app.start_bat()
        assert app.app_state is State.ERROR and not app.group.starts
    return False, "Расхождение с манифестом блокирует запуск"

@case
def native_identity_checks_integrity(root):
    with app_scenario(root) as app:
        app.identity_events = queue.Queue()
        (root / 'engine/bin/test.bin').write_bytes(b'synthetic modified resource')
        with patch.object(base.subprocess, 'run') as spawn:
            app.request_native_identity()
            assert 'контрольн' in app.identity_events.get(timeout=5).lower()
            spawn.assert_not_called()
    return False, "Чтение версии ядра не запускает повреждённый комплект"

@case
def engine_log_limit(root):
    import io
    log = root / 'engine.log'
    log.write_bytes(b'header\n')
    source = io.BytesIO(b'x' * (base.ENGINE_LOG_LIMIT * 2))
    base.record_engine_output(source, log)
    assert source.closed and log.stat().st_size <= base.ENGINE_LOG_LIMIT
    assert log.read_bytes().endswith(b'engine log limit reached ---\r\n')
    return False, "Поток журнала читается до EOF, файл остаётся в пределах лимита"

@case
def initialization_failure_never_active(root):
    with app_scenario(root) as app:
        app.group.is_ready = Mock(return_value=False)
        app.start_bat()
        app.tick()
        assert app.group.job is not None and app.app_state is State.STARTING
        app.group.code = 1
        app.tick()
        assert app.app_state is State.ERROR and app.group.job is None
    return False, "Живой PID и последующий сбой инициализации не дают ACTIVE"

@case
def readiness_frames_are_per_launch(root):
    del root
    current, old = base.EngineReadiness(), base.EngineReadiness()
    current.feed(old.frame + b"\n" + current.frame + b" extra\n")
    assert current.ready_at is None
    current.feed(current.frame[:20])
    current.feed(current.frame[20:] + b"\r")
    assert current.ready_at is None
    current.feed(b"\n")
    assert current.ready_at is not None
    return False, "Сигнал прошлого запуска и неполные строки игнорируются"

if __name__ == '__main__':
    print(f'Kitsune {VERSION} | Python {sys.version.split()[0]} | {sys.platform} | simulated OS/UI, local files')
    found = 0
    for func in cases:
        with tempfile.TemporaryDirectory(prefix='audit-39-') as tmp:
            issue, result = func(Path(tmp))
            print('FAIL' if issue else 'PASS', func.__name__, '—', result)
            found += int(issue)
    print(f'Сценариев {len(cases)}, ошибок {found}, успешно {len(cases)-found}.')
    sys.exit(int(bool(found)))
