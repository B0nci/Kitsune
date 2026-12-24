"""Development entry point: extend the existing Kitsune UI without replacing its artwork."""
from pathlib import Path
import queue
import threading
import time
from tkinter import filedialog, messagebox

import kitsune_launcher as legacy
import runtime_features as runtime
import engine_updates
import game_diagnostics

ctk = legacy.ctk
State = legacy.State


class EliteLauncher37(legacy.EliteLauncher):
    def __init__(self):
        # The legacy main() takes the single-instance lock before constructing this UI.
        try:
            recovery = engine_updates.recover_interrupted_update(legacy.APP_DIR)
            if recovery:
                legacy.BASE_DIR, legacy.ENGINE_CONFIG_ERROR = legacy.resolve_engine_dir(legacy.APP_DIR)
                legacy.logger.warning(recovery)
        except (OSError, ValueError) as error:
            legacy.logger.exception('Interrupted engine update recovery failed')
            if legacy.BASE_DIR.resolve() in (legacy.APP_DIR.resolve(), (legacy.APP_DIR / 'engine').resolve()):
                legacy.ENGINE_CONFIG_ERROR = 'Восстановление движка: ' + str(error)
        self.advanced_dialog = None
        self.history_dialog = None
        self.game_dialog = None
        self.game_stop = None
        self.game_events = None
        self.game_report = ""
        self.history_path = legacy.LOG_DIR / "service-history.json"
        self.native_identity = "Версия ядра не проверена"
        self.identity_busy = False
        self.identity_events = queue.Queue()
        self.profiles_path = legacy.LOG_DIR / 'profiles.json'
        self.service_profiles = runtime.load_profiles(self.profiles_path, legacy.STRATEGY_COMMANDS)
        self.retry_budget = runtime.RestartBudget()
        self.auto_restart = False  # Explicit opt-in during this session.
        self.retry_after = None
        self.telemetry = queue.Queue()
        self.update_events = queue.Queue()
        self.engine_operation = False
        self.testing = None
        self.probe_busy = False
        self.last_diagnostic = ''
        self.next_metrics = 0.0
        super().__init__()
        self.after(200, self.poll_advanced)

    def open_diagnostics(self):
        already = self.alive(self.diagnostic_dialog)
        super().open_diagnostics()
        if not already:
            header = self.diag_log_title.master
            self.flat_button(header, 'Расширенные', self.open_advanced, width=120).pack(side='right', padx=8)

    def open_advanced(self):
        if self.alive(self.advanced_dialog):
            self.advanced_dialog.lift()
            return
        dialog = self.window('Kitsune — расширенная диагностика', '650x710')
        self.advanced_dialog = dialog
        dialog.protocol('WM_DELETE_WINDOW', self.close_advanced)
        outer = ctk.CTkFrame(dialog, fg_color='transparent')
        outer.pack(fill='both', expand=True, padx=24, pady=20)
        ctk.CTkLabel(outer, text='Сервисы и диагностика', font=self.font_title).pack(anchor='w')
        self.metrics_label = ctk.CTkLabel(outer, text='', anchor='w', justify='left', wraplength=580)
        self.metrics_label.pack(fill='x', pady=8)
        self.service_menu = ctk.CTkOptionMenu(outer, values=list(runtime.SERVICES), command=self.refresh_profile,
                                               fg_color='#282828', button_color='#404040')
        self.service_menu.pack(fill='x', pady=5)
        self.profile_label = ctk.CTkLabel(outer, text='', anchor='w')
        self.profile_label.pack(fill='x')
        for title, action in [('Сохранить текущую стратегию для сервиса', self.save_service_profile),
                              ('Выбрать сохранённую стратегию', self.use_service_profile),
                              ('Проверить HTTPS и задержку', self.request_service_probe),
                              ('Автоподбор стратегий', self.start_autotest),
                              ('Отменить автоподбор', self.cancel_autotest)]:
            self.flat_button(outer, title, action, height=32).pack(fill='x', pady=3)
        self.result_label = ctk.CTkLabel(outer, text='HTTPS-ответ не гарантирует работу видео, голоса или игры.',
                                       wraplength=580, justify='left', anchor='w')
        self.result_label.pack(fill='x', pady=5)
        self.restart_switch = ctk.CTkSwitch(outer, text='Автоперезапуск при сбое (до 2 попыток за 2 минуты)',
                                            command=self.toggle_restart)
        self.restart_switch.pack(anchor='w', pady=6)
        if self.auto_restart:
            self.restart_switch.select()
        row = ctk.CTkFrame(outer, fg_color='transparent')
        row.pack(fill='x', pady=5)
        self.flat_button(row, 'Создать копию', self.backup).pack(side='left', fill='x', expand=True, padx=(0, 4))
        self.flat_button(row, 'Восстановить', self.restore).pack(side='left', fill='x', expand=True, padx=(0, 4))
        self.flat_button(row, 'История проверок', self.open_service_history).pack(side='left', fill='x', expand=True)
        updates = ctk.CTkFrame(outer, fg_color='transparent')
        updates.pack(fill='x', pady=4)
        self.flat_button(updates, 'Обновить из ZIP', self.request_engine_update).pack(side='left', fill='x', expand=True, padx=(0, 4))
        self.flat_button(updates, 'Откат движка', self.request_engine_rollback).pack(side='left', fill='x', expand=True, padx=(0, 4))
        self.flat_button(updates, 'Версия ядра', self.request_native_identity).pack(side='left', fill='x', expand=True)
        self.flat_button(outer, 'Диагностика игрового процесса', self.open_game_diagnostics).pack(fill='x', pady=4)
        self.refresh_profile()
        self.update_metrics()
        dialog.lift()

    def close_advanced(self):
        self.cancel_autotest()
        self.close_game_diagnostics()
        self.close_simple_dialog('history_dialog')
        self.close_simple_dialog('advanced_dialog')

    def open_game_diagnostics(self):
        if self.alive(self.game_dialog):
            self.game_dialog.lift()
            return
        dialog = self.window('Kitsune — игровые соединения', '750x570')
        self.game_dialog = dialog
        dialog.protocol('WM_DELETE_WINDOW', self.close_game_diagnostics)
        outer = ctk.CTkFrame(dialog, fg_color='transparent')
        outer.pack(fill='both', expand=True, padx=20, pady=16)
        ctk.CTkLabel(outer, text='Выбери запущенный процесс игры', font=self.font_title).pack(anchor='w')
        ctk.CTkLabel(outer, text='Снимки каждые 2 секунды, максимум 30 минут. TCP: адрес и состояние; '
                     'UDP: только локальный порт. Причина сбоя не определяется автоматически.',
                     wraplength=690, justify='left').pack(anchor='w', pady=6)
        self.game_menu = ctk.CTkOptionMenu(outer, values=['Выбери процесс'])
        self.game_menu.pack(fill='x', pady=4)
        row = ctk.CTkFrame(outer, fg_color='transparent')
        row.pack(fill='x', pady=5)
        self.flat_button(row, 'Обновить список', self.refresh_game_processes).pack(side='left', expand=True, fill='x', padx=2)
        self.flat_button(row, 'Начать', self.start_game_diagnostics).pack(side='left', expand=True, fill='x', padx=2)
        self.flat_button(row, 'Остановить', self.stop_game_diagnostics).pack(side='left', expand=True, fill='x', padx=2)
        self.flat_button(row, 'Сохранить отчёт', self.save_game_diagnostics).pack(side='left', expand=True, fill='x', padx=2)
        self.game_status = ctk.CTkLabel(outer, text='Наблюдение выключено. IP-адреса сохраняются только по кнопке.', wraplength=690)
        self.game_status.pack(anchor='w', pady=4)
        self.game_box = ctk.CTkTextbox(outer, wrap='word', fg_color='#171717', corner_radius=0)
        self.game_box.pack(fill='both', expand=True)
        self.game_box.configure(state='disabled')
        self.game_report = ''
        self.refresh_game_processes()
        self.poll_game_diagnostics(dialog)

    def refresh_game_processes(self):
        if self.game_stop is not None:
            return
        choices = {}
        for process in legacy.psutil.process_iter(['pid', 'name']):
            try:
                name = process.info['name']
                if name:
                    choices[f"{name} · PID {process.pid}"] = (process.pid, process.create_time())
            except (legacy.psutil.Error, OSError):
                continue
        self.game_choices = choices
        self.game_menu.configure(values=['Выбери процесс'] + sorted(choices, key=str.casefold))
        self.game_menu.set('Выбери процесс')

    def start_game_diagnostics(self):
        if self.game_stop is not None:
            return
        selection = self.game_menu.get()
        identity = self.game_choices.get(selection)
        if identity is None:
            self.game_status.configure(text='Сначала выбери процесс игры.')
            return
        try:
            process = legacy.psutil.Process(identity[0])
            if not process.is_running() or process.create_time() != identity[1]:
                raise RuntimeError('Процесс изменился. Обнови список.')
        except (legacy.psutil.Error, OSError, RuntimeError) as error:
            self.game_status.configure(text=str(error))
            return
        stop = self.game_stop = threading.Event()
        events = self.game_events = queue.Queue(maxsize=1)
        self.game_selection = selection
        self.game_report = ''
        self.game_box.configure(state='normal')
        self.game_box.delete('1.0', 'end')
        self.game_box.configure(state='disabled')
        self.game_menu.configure(state='disabled')
        self.game_status.configure(text='Наблюдение активно. Воспроизведи проблему в игре.')
        def publish(report, finished):
            try:
                events.get_nowait()
            except queue.Empty:
                pass
            events.put_nowait((report, finished))
        threading.Thread(target=game_diagnostics.monitor, args=(process, identity[1], stop, publish), daemon=True).start()

    def poll_game_diagnostics(self, dialog):
        if self.closed or self.game_dialog is not dialog or not self.alive(dialog):
            return
        if self.game_events is not None:
            try:
                report, finished = self.game_events.get_nowait()
            except queue.Empty:
                pass
            else:
                self.game_report = f'{self.game_selection}\n{report}'
                self.game_box.configure(state='normal')
                self.game_box.delete('1.0', 'end')
                self.game_box.insert('1.0', self.game_report)
                self.game_box.see('end')
                self.game_box.configure(state='disabled')
                if finished:
                    self.game_stop = None
                    self.game_events = None
                    self.game_menu.configure(state='normal')
                    self.game_status.configure(text='Наблюдение завершено. Можно сохранить отчёт.')
        dialog.after(300, lambda: self.poll_game_diagnostics(dialog))

    def stop_game_diagnostics(self):
        if self.game_stop is not None:
            self.game_stop.set()
            self.game_status.configure(text='Завершение наблюдения…')

    def save_game_diagnostics(self):
        if not self.game_report:
            self.game_status.configure(text='Нет данных для сохранения.')
            return
        path = filedialog.asksaveasfilename(parent=self.game_dialog, defaultextension='.txt',
                                           filetypes=[('Текстовый отчёт', '*.txt')])
        if path:
            try:
                Path(path).write_text('Kitsune — игровые соединения\n'
                                      'TCP: снимки состояний; UDP: локальные сокеты. '
                                      'Не является доказательством блокировки.\n' + self.game_report,
                                      encoding='utf-8-sig')
                self.game_status.configure(text='Отчёт сохранён. Он содержит IP-адреса TCP-соединений.')
            except OSError as error:
                self.game_status.configure(text='Ошибка сохранения: ' + str(error))

    def close_game_diagnostics(self):
        if self.game_stop is not None:
            self.game_stop.set()
        self.game_stop = None
        self.game_events = None
        self.game_report = ''
        self.close_simple_dialog('game_dialog')

    def result(self, text):
        if self.alive(self.advanced_dialog):
            self.result_label.configure(text=text)

    def refresh_profile(self, _value=None):
        service = self.service_menu.get()
        self.profile_label.configure(text='Профиль: ' + self.service_profiles.get(service, 'не выбран'))

    def save_service_profile(self):
        try:
            name = self.selected_bat().name
            profiles = dict(self.service_profiles)
            profiles[self.service_menu.get()] = name
            runtime.save_profiles(self.profiles_path, profiles, legacy.STRATEGY_COMMANDS)
            self.service_profiles = profiles
            self.refresh_profile()
        except (OSError, ValueError) as error:
            self.result(str(error))

    def use_service_profile(self):
        name = self.service_profiles.get(self.service_menu.get())
        if name not in self.presets or self.testing or self.engine_operation:
            self.result('Профиль недоступен или выполняется автоподбор.')
            return
        self.choose_strategy(name)
        self.result(f'Выбрано: {name}')

    def request_service_probe(self):
        if self.testing or self.probe_busy:
            return
        self.probe_busy = True
        service = self.service_menu.get()
        self.result('Проверка HTTPS…')
        threading.Thread(target=self.worker_probe, args=(service, None), daemon=True).start()

    def worker_probe(self, service, token):
        try:
            result = runtime.probe_service(service)
        except Exception as error:
            result = runtime.ProbeResult(None, None, str(error)[:150])
        self.telemetry.put((service, token, result))

    def start_autotest(self):
        if self.testing or self.probe_busy or self.group.job is not None or self.closing or self.engine_operation or self.identity_busy:
            self.result('Сначала останови движок и заверши текущую проверку.')
            return
        if not self.presets:
            self.result('Нет доступных стратегий.')
            return
        full = messagebox.askyesnocancel(legacy.APP_NAME, 'Проверить все доступные стратегии HTTPS-запросами? Да — все; Нет — первые 5; Отмена — не запускать.', parent=self.advanced_dialog)
        if full is None:
            return
        self.cancel_restart()
        names = [n for n in dict.fromkeys([self.selected_preset] + list(self.presets)) if n in self.presets]
        self.testing = {'service': self.service_menu.get(), 'names': names if full else names[:5],
                        'results': [], 'phase': 'next', 'token': object(), 'name': None}
        self.autotest_step()

    def autotest_step(self):
        test = self.testing
        if not test or self.closed or self.closing:
            return
        phase = test['phase']
        if phase == 'next':
            if self.group.job is not None:
                return
            if not test['names']:
                name = runtime.best_strategy(test['results'])
                self.testing = None
                if name:
                    self.choose_strategy(name)
                    self.result('Лучшая по HTTPS-задержке: ' + name + '. Запусти её вручную.')
                    self.journal('Автоподбор: ' + test['service'] + ' — ' + name)
                else:
                    self.result('Рабочий HTTPS-ответ не обнаружен; выбор сохранён.')
                return
            test['name'] = name = test['names'].pop(0)
            self.result('Проверяется: ' + name)
            try:
                self.launch(Path(name))
                test['phase'] = 'starting'
            except Exception as error:
                self.set_state(State.ERROR, str(error))
                self.group.close()
                test['phase'] = 'next'
        elif phase == 'starting':
            if self.app_state is State.ACTIVE:
                test['phase'] = 'probing'
                threading.Thread(target=self.worker_probe, args=(test['service'], test['token']), daemon=True).start()
            elif self.app_state is State.ERROR:
                test['phase'] = 'next'
        elif phase == 'probing' and self.app_state is State.ERROR:
            test['token'] = object()  # Discard any delayed response from this failed engine.
            test['phase'] = 'next'
        elif phase == 'stopping' and self.group.job is None:
            test['phase'] = 'next'

    def cancel_autotest(self):
        if self.testing is None:
            return
        self.testing = None
        if self.group.job is not None and not self.closing and self.app_state is not State.STOPPING:
            super().stop_bat()
        self.result('Автоподбор отменён.')

    def poll_advanced(self):
        if self.closed:
            return
        try:
            while True:
                service, token, result = self.telemetry.get_nowait()
                if token is None:
                    self.probe_busy = False
                    self.result(f'{service}: {result.describe()}')
                    self.journal(f'{service}: {result.describe()}')
                elif self.testing and not self.closing and token is self.testing['token'] and self.testing['phase'] == 'probing':
                    test = self.testing
                    if self.app_state is State.ACTIVE and self.current_preset == test['name']:
                        test['results'].append((test['name'], result))
                        self.journal(f"{service} · {test['name']}: {result.describe()}")
                    test['token'] = object()
                    test['phase'] = 'stopping'
                    super().stop_bat()
        except queue.Empty:
            pass
        try:
            while True:
                result = self.update_events.get_nowait()
                self.engine_operation = False
                self.result(result)
                self.journal(result)
                self.native_identity = "Версия ядра не проверена"
                if self.preferences.settings["tray_notifications"]:
                    self.tray.notify("Kitsune: " + result[:120])
                self.update_start_caption()
        except queue.Empty:
            pass
        try:
            while True:
                self.native_identity = self.identity_events.get_nowait()
                self.identity_busy = False
                self.journal(self.native_identity)
                if self.alive(self.advanced_dialog):
                    self.update_metrics()
        except queue.Empty:
            pass
        try:
            self.autotest_step()
            if self.alive(self.advanced_dialog) and time.monotonic() >= self.next_metrics:
                self.next_metrics = time.monotonic() + 2
                self.update_metrics()
        except Exception as error:
            legacy.logger.exception('Advanced operation failed')
            self.cancel_autotest()
            self.result(str(error))
        if not self.closed:
            self.after(200, self.poll_advanced)

    def update_metrics(self):
        memory = '—'
        if self.target:
            try:
                memory = f'{legacy.psutil.Process(self.target[1]).memory_info().rss / 1024**2:.1f} МБ'
            except legacy.psutil.Error:
                pass
        self.metrics_label.configure(text=f'Движок: {self.app_state.value[0]} · RAM: {memory}\n{self.native_identity}\n{self.last_diagnostic}')

    def set_state(self, state, detail=''):
        super().set_state(state, detail)
        self.last_diagnostic = runtime.diagnose(detail) if state is State.ERROR else ''
        if state is State.ERROR and self.alive(self.advanced_dialog):
            self.update_metrics()

    def toggle_restart(self):
        self.auto_restart = bool(self.restart_switch.get())
        if not self.auto_restart:
            self.cancel_restart()

    def cancel_restart(self):
        if self.retry_after is not None:
            self.after_cancel(self.retry_after)
            self.retry_after = None

    def monitor(self):
        previous, name = self.app_state, self.current_preset
        super().monitor()
        if (previous is State.ACTIVE and self.app_state is State.ERROR and self.group.job is None
                and self.auto_restart and not self.testing and not self.engine_operation and not self.identity_busy and not self.closing and not self.closed
                and name in self.presets and self.retry_budget.permit(time.monotonic())):
            self.retry_after = self.after(3000, lambda: self.restart_owned(name))
            self.journal("Автоперезапуск: " + name)
            if self.preferences.settings["tray_notifications"]:
                self.tray.notify("Kitsune: запланирован автоперезапуск")

    def restart_owned(self, name):
        self.retry_after = None
        if (not self.closed and not self.closing and self.auto_restart and not self.testing and not self.engine_operation and not self.identity_busy
                and self.app_state is State.ERROR and self.group.job is None and name in self.presets):
            try:
                self.launch(Path(name))
            except Exception as error:
                self.set_state(State.ERROR, str(error))

    def start_bat(self):
        self.cancel_restart()
        if self.engine_operation or self.identity_busy:
            self.result("Дождись завершения операции с движком.")
        elif not self.testing:
            super().start_bat()

    def stop_bat(self):
        self.cancel_restart()
        if self.testing:
            self.cancel_autotest()
        else:
            super().stop_bat()

    def settings_files(self):
        return {'preferences': legacy.PREFERENCES_PATH, 'profiles': self.profiles_path,
                'service_history': self.history_path,
                'game_filter': legacy.BASE_DIR / 'utils' / 'game_filter.enabled',
                'youtube_ws': legacy.BASE_DIR / 'utils' / 'youtube_ws.enabled'}

    def backup(self):
        if self.engine_operation:
            self.result('Дождись завершения обновления движка.')
            return
        path = filedialog.asksaveasfilename(parent=self.advanced_dialog, defaultextension='.json',
                                           filetypes=[('Kitsune backup', '*.json')])
        if path:
            try:
                runtime.backup_settings(path, self.settings_files())
                self.result('Резервная копия сохранена.')
            except (OSError, ValueError) as error:
                self.result(str(error))

    def restore(self):
        if self.group.job is not None or self.testing or self.engine_operation:
            self.result('Останови движок перед восстановлением настроек.')
            return
        path = filedialog.askopenfilename(parent=self.advanced_dialog, filetypes=[('Kitsune backup', '*.json')])
        if path and messagebox.askyesno(legacy.APP_NAME, 'Заменить текущие настройки резервной копией?', parent=self.advanced_dialog):
            try:
                runtime.restore_settings(path, self.settings_files())
                self.preferences = legacy.StrategyPreferences()
                self.selected_preset = None  # Apply the restored selection on refresh.
                self.service_profiles = runtime.load_profiles(self.profiles_path, legacy.STRATEGY_COMMANDS)
                self.refresh_strategies()
                self.refresh_profile()
                self.result('Настройки восстановлены.')
            except (OSError, ValueError) as error:
                self.result(str(error))

    def journal(self, event):
        try:
            runtime.record_history(self.history_path, event)
        except OSError:
            legacy.logger.exception('Could not write service history')

    def open_service_history(self):
        if self.alive(self.history_dialog):
            self.history_dialog.lift()
            return
        dialog = self.window('Kitsune — история проверок', '620x430')
        self.history_dialog = dialog
        dialog.protocol('WM_DELETE_WINDOW', lambda: self.close_simple_dialog('history_dialog'))
        box = ctk.CTkTextbox(dialog, corner_radius=0, fg_color='#171717', wrap='word')
        box.pack(fill='both', expand=True, padx=20, pady=20)
        lines = [legacy.datetime.fromtimestamp(row['time']).strftime('%d.%m %H:%M') + '  ' + row['event']
                 for row in reversed(runtime.load_history(self.history_path))]
        box.insert('1.0', '\n'.join(lines) or 'История пока пуста.')
        box.configure(state='disabled')

    def request_native_identity(self):
        if self.identity_busy or self.engine_operation or self.group.job is not None or self.testing:
            self.result('Сначала останови движок и заверши текущие операции.')
            return
        if legacy.BASE_DIR.resolve() != (legacy.APP_DIR / 'engine').resolve():
            self.result('Проверка версии доступна для встроенного движка.')
            return
        self.cancel_restart()
        self.identity_busy = True
        self.result('Чтение версии ядра…')
        program = legacy.BASE_DIR / 'bin' / 'winws2.exe'
        def worker():
            try:
                args = dict(cwd=program.parent, capture_output=True, timeout=8,
                            creationflags=legacy.subprocess.CREATE_NO_WINDOW)
                result = legacy.subprocess.run([str(program), '--kitsune-info'], **args)
                if result.returncode == 0:
                    identity = runtime.decode_native_info(result.stdout.decode('utf-8').strip())
                else:
                    result = legacy.subprocess.run([str(program), '--version'], **args)
                    if result.returncode != 0:
                        raise RuntimeError(f'Код чтения версии: {result.returncode}')
                    identity = result.stdout.decode('utf-8', errors='replace').strip().splitlines()[0][:150]
            except Exception as error:
                identity = 'Не удалось прочитать версию: ' + str(error)[:120]
            self.identity_events.put(identity)
        threading.Thread(target=worker, daemon=True).start()

    def can_change_engine(self):
        if self.engine_operation or self.identity_busy or self.testing or self.group.job is not None or self.closing or self.alive(self.engine_settings_dialog):
            self.result('Сначала останови движок и заверши текущие операции.')
            return False
        if legacy.BASE_DIR.resolve() != (legacy.APP_DIR / 'engine').resolve():
            self.result('Обновление доступно только для встроенного движка Kitsune.')
            return False
        try:
            conflicts = legacy.external_conflicts()
            if conflicts:
                self.result('Останови конфликтующие экземпляры вручную: ' + '; '.join(conflicts))
                return False
        except Exception as error:
            self.result(str(error))
            return False
        return True

    def request_engine_update(self):
        if not self.can_change_engine():
            return
        path = filedialog.askopenfilename(parent=self.advanced_dialog, filetypes=[('Engine ZIP', '*.zip')])
        if not path:
            return
        dialog = ctk.CTkInputDialog(title='SHA-256 архива', text='Введи SHA-256 из доверенного источника (не из неизвестного архива).')
        expected = dialog.get_input()
        if not expected:
            return
        if not messagebox.askyesno(legacy.APP_NAME, 'Устанавливай только проверенный движок из доверенного источника. Продолжить?', parent=self.advanced_dialog):
            return
        if self.can_change_engine():
            self.run_engine_operation(engine_updates.install_update, legacy.APP_DIR, path, expected.strip())

    def request_engine_rollback(self):
        if self.can_change_engine() and messagebox.askyesno(legacy.APP_NAME, 'Вернуть предыдущую копию движка и её настройки?', parent=self.advanced_dialog):
            if self.can_change_engine():
                self.run_engine_operation(engine_updates.rollback, legacy.APP_DIR)

    def run_engine_operation(self, action, *args):
        self.cancel_restart()
        self.engine_operation = True
        self.result('Обработка движка… не закрывай Kitsune.')
        def worker():
            try:
                action(*args)
                result = 'Операция завершена. Проверь запуск движка.'
            except Exception as error:
                legacy.logger.exception('Engine update/rollback failed')
                result = str(error)
            self.update_events.put(result)
        threading.Thread(target=worker, daemon=False).start()

    def open_engine_settings(self):
        if self.engine_operation:
            messagebox.showwarning(legacy.APP_NAME, 'Дождись завершения обновления движка.', parent=self)
            return
        super().open_engine_settings()

    def request_exit(self):
        if self.engine_operation:
            messagebox.showwarning(legacy.APP_NAME, 'Дождись завершения обновления движка.', parent=self)
            return
        super().request_exit()

    def request_uninstall(self):
        if self.engine_operation:
            messagebox.showwarning(legacy.APP_NAME, 'Дождись завершения обновления движка.', parent=self)
            return
        super().request_uninstall()

    def destroy_app(self):
        self.cancel_restart()
        self.testing = None
        self.close_game_diagnostics()
        self.close_simple_dialog('history_dialog')
        self.close_simple_dialog('advanced_dialog')
        super().destroy_app()


if __name__ == '__main__':
    # Reuse the original elevation, single instance, Job Object and shutdown flow.
    if not getattr(legacy.sys, 'frozen', False) and not legacy.ctypes.windll.shell32.IsUserAnAdmin():
        messagebox.showerror(legacy.APP_NAME, 'Для запуска исходников открой терминал от администратора.')
    else:
        legacy.EliteLauncher = EliteLauncher37
        legacy.main()
