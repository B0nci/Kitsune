"""Development entry point: extend the existing Kitsune UI without replacing its artwork."""
from pathlib import Path
import queue
import threading
import time
from tkinter import filedialog, messagebox, ttk

import kitsune_launcher as legacy
import runtime_features as runtime
import engine_updates
import game_diagnostics
import user_lists

ctk = legacy.ctk
State = legacy.State
ALL_RULES = "Все стратегии"
ALL_ADDRESS_SOURCES = "Все источники"
_original_build_engine_command = legacy.build_engine_command


def build_engine_command(name, engine_dir, config_values):
    command = _original_build_engine_command(name, engine_dir, config_values)
    return user_lists.attach_command(command, engine_dir, legacy.LOG_DIR,
                                     user_lists.effective_entries(legacy.LOG_DIR, name))


# Route all existing ProcessGroup starts through the v3.8 list adapter.
legacy.build_engine_command = build_engine_command


class KitsuneApp(legacy.EliteLauncher):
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
        self.user_lists_dialog = None
        self.address_view_dialog = None
        self.address_view_after = None
        self.address_view_cancel = None
        self.address_view_token = None
        self.address_view_events = queue.Queue()
        self.address_view_offset = 0
        self.address_view_total = None
        self.rules_apply = None
        self.rules_recovery_after = None
        self.rules_scope = None
        self.rules_saved_text = ""
        self.rules_acknowledged = set()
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
        self.started_engine = None
        self.probe_busy = False
        self.service_checks = {}
        self.last_diagnostic = ''
        self.next_metrics = 0.0
        super().__init__()
        self.after(200, self.poll_advanced)

    def window(self, title, size, *, deferred=False):
        dialog = ctk.CTkToplevel(self)
        if deferred:
            dialog.withdraw()
        dialog.title(title)
        dialog.geometry(size)
        if not deferred:
            dialog.resizable(False, False)
        dialog.configure(fg_color="#101010")
        if not deferred:
            dialog.transient(self)

        def restore_icon():
            if self.closed or not self.alive(dialog):
                return
            try:
                if self.icon_file.is_file():
                    dialog.iconbitmap(str(self.icon_file))
                elif getattr(self, "window_icon", None) is not None:
                    dialog.iconphoto(False, self.window_icon)
            except Exception:
                legacy.logger.exception("Could not set dialog icon")

        restore_icon()
        # CTkToplevel may apply its default icon asynchronously on Windows.
        self.after(350, restore_icon)
        if not deferred and self.preferences.settings["animations"]:
            self.fade_dialog(dialog)
        return dialog

    def fade_dialog(self, dialog, *, initial=0.16, complete=None):
        """Start the opacity transition once the new window is mapped."""
        duration = 0.25
        started = False

        def frame(start):
            if self.closed or not self.alive(dialog):
                return
            progress = min(1.0, (time.monotonic() - start) / duration)
            if not self.preferences.settings["animations"]:
                progress = 1.0
            eased = progress * progress * (3 - 2 * progress)
            try:
                dialog.attributes("-alpha", initial + (1 - initial) * eased)
                if progress < 1.0:
                    self.after(16, lambda: frame(start))
                elif complete is not None:
                    complete()
            except legacy.tkinter.TclError:
                legacy.logger.exception("Could not animate dialog")

        def begin():
            nonlocal started
            if started or self.closed or not self.alive(dialog):
                return
            started = True
            self.after_idle(lambda: frame(time.monotonic()))

        def on_map(event):
            if event.widget is dialog:
                begin()

        try:
            dialog.attributes("-alpha", initial)
            dialog.bind("<Map>", on_map, add="+")
            if dialog.winfo_ismapped():
                begin()
        except legacy.tkinter.TclError:
            legacy.logger.exception("Could not initialize dialog animation")
            try:
                dialog.attributes("-alpha", 1.0)
            except legacy.tkinter.TclError:
                pass

    def open_settings(self):
        if self.alive(self.settings_dialog):
            self.show_tool_dialog(self.settings_dialog)
            return
        try:
            super().open_settings(deferred=True)
            outer = self.settings_tray_label.master
            footer = outer.winfo_children()[-1]
            row = ctk.CTkFrame(outer, fg_color='transparent')
            row.pack(fill='x', pady=(8, 0), before=footer)
            self.flat_button(row, 'Мои адреса', self.open_user_lists, height=34).pack(
                side='left', fill='x', expand=True, padx=(0, 4))
            self.flat_button(row, 'Все адреса', self.open_address_view, height=34).pack(
                side='left', fill='x', expand=True)
            self.show_tool_dialog(self.settings_dialog, opening=True)
        except Exception:
            self.close_simple_dialog('settings_dialog')
            raise

    def open_user_lists(self):
        if self.alive(self.user_lists_dialog):
            self.user_lists_dialog.lift()
            return
        try:
            entries = user_lists.load(legacy.LOG_DIR)
        except (OSError, ValueError) as error:
            messagebox.showerror(legacy.APP_NAME, str(error), parent=self)
            return
        dialog = self.window('Kitsune — мои адреса', '590x640')
        self.user_lists_dialog = dialog
        self.rules_scope = None
        self.rules_saved_text = user_lists.serialize(entries)
        self.rules_acknowledged.clear()
        dialog.protocol('WM_DELETE_WINDOW', self.close_user_lists)
        outer = ctk.CTkFrame(dialog, fg_color='transparent')
        outer.pack(fill='both', expand=True, padx=24, pady=20)
        header = ctk.CTkFrame(outer, fg_color='transparent')
        header.pack(fill='x')
        ctk.CTkLabel(header, text='Мои адреса', font=self.font_title).pack(side='left')
        self.flat_button(header, 'Все адреса', self.open_address_view, width=125).pack(side='right')
        ctk.CTkLabel(outer, text='Домен, HTTP(S)-ссылка, IPv4/IPv6 или CIDR. '
                     'Один адрес на строку; ссылка применяется ко всему домену.',
                     wraplength=530, justify='left', anchor='w').pack(fill='x', pady=6)
        self.rules_scope_menu = ctk.CTkOptionMenu(
            outer, values=[ALL_RULES, *legacy.STRATEGY_COMMANDS],
            command=self.change_rules_scope, fg_color='#282828', button_color='#404040')
        self.rules_scope_menu.pack(fill='x', pady=4)
        self.rules_scope_menu.set(ALL_RULES)
        ctk.CTkLabel(outer, text='Общий список используется всегда. Отдельный — только в выбранной стратегии.',
                     wraplength=530, justify='left', anchor='w').pack(fill='x', pady=3)
        row = ctk.CTkFrame(outer, fg_color='transparent')
        row.pack(fill='x', pady=4)
        self.rules_entry = ctk.CTkEntry(row, placeholder_text='example.com')
        self.rules_entry.pack(side='left', fill='x', expand=True, padx=(0, 6))
        self.flat_button(row, 'Добавить', self.add_user_address, width=100).pack(side='right')
        self.rules_entry.bind('<Return>', lambda _event: self.add_user_address())
        search_row = ctk.CTkFrame(outer, fg_color='transparent')
        search_row.pack(fill='x', pady=4)
        self.rules_search = ctk.CTkEntry(search_row, placeholder_text='Поиск в списках Kitsune и движка')
        self.rules_search.pack(side='left', fill='x', expand=True, padx=(0, 6))
        self.flat_button(search_row, 'Найти', self.find_user_address, width=100).pack(side='right')
        self.rules_search.bind('<Return>', lambda _event: self.find_user_address())
        self.rules_box = ctk.CTkTextbox(outer, fg_color='#171717', corner_radius=0, wrap='none')
        self.rules_box.pack(fill='both', expand=True, pady=6)
        self.rules_box.insert('1.0', user_lists.serialize(entries))
        self.rules_status = ctk.CTkLabel(outer, text='Можно редактировать или удалять строки. '
                                         'Изменения вступят в силу после сохранения.',
                                         wraplength=530, justify='left', anchor='w')
        self.rules_status.pack(fill='x', pady=4)
        row = ctk.CTkFrame(outer, fg_color='transparent')
        row.pack(fill='x', pady=4)
        self.flat_button(row, 'Импорт TXT', self.import_user_addresses).pack(side='left', fill='x', expand=True, padx=(0, 4))
        self.flat_button(row, 'Экспорт TXT', self.export_user_addresses).pack(side='left', fill='x', expand=True, padx=(0, 4))
        self.flat_button(row, 'Сохранить и применить', self.apply_user_addresses,
                         fg_color='#eeeeee', text_color='#111111', hover_color='#cccccc').pack(side='left', fill='x', expand=True)
        dialog.lift()

    def open_address_view(self):
        if self.alive(self.address_view_dialog):
            self.address_view_dialog.lift()
            return
        dialog = self.window('Kitsune — все адреса', '830x600')
        self.address_view_dialog = dialog
        dialog.protocol('WM_DELETE_WINDOW', self.close_address_view)
        outer = ctk.CTkFrame(dialog, fg_color='transparent')
        outer.pack(fill='both', expand=True, padx=20, pady=18)
        ctk.CTkLabel(outer, text='Все адреса', font=self.font_title).pack(anchor='w')
        ctk.CTkLabel(outer, text='Подключённые файлы и сохранённые профили · только чтение',
                     anchor='w').pack(fill='x', pady=(4, 8))
        row = ctk.CTkFrame(outer, fg_color='transparent')
        row.pack(fill='x')
        self.address_view_filter = ctk.CTkEntry(row, placeholder_text='Фильтр по адресу или имени списка')
        self.address_view_filter.pack(side='left', fill='x', expand=True, padx=(0, 6))
        self.address_view_filter.bind('<KeyRelease>', lambda _event: self.queue_address_view())
        options = [ALL_ADDRESS_SOURCES, *user_lists.browser_sources(legacy.LOG_DIR)]
        self.address_view_source = ctk.CTkOptionMenu(row, values=options, width=240,
                                                     command=lambda _value: self.queue_address_view(0),
                                                     fg_color='#282828', button_color='#404040')
        self.address_view_source.pack(side='left', padx=(0, 6))
        self.address_view_source.set(ALL_ADDRESS_SOURCES)
        self.flat_button(row, 'Обновить', self.refresh_address_view, width=92).pack(side='right')
        table = ctk.CTkFrame(outer, fg_color='#171717', corner_radius=0)
        table.pack(fill='both', expand=True, pady=10)
        style = ttk.Style(table)
        style.configure('KitsuneAddresses.Treeview', background='#171717', fieldbackground='#171717',
                        foreground='#eeeeee', rowheight=27, borderwidth=0, font=('Segoe UI', 10))
        style.configure('KitsuneAddresses.Treeview.Heading', background='#292929',
                        foreground='#dddddd', font=('Segoe UI', 10, 'bold'))
        style.map('KitsuneAddresses.Treeview', background=[('selected', '#454545')],
                  foreground=[('selected', '#ffffff')])
        self.address_view_table = ttk.Treeview(table, columns=('address', 'source', 'kind'),
                                               show='headings', selectmode='browse',
                                               style='KitsuneAddresses.Treeview')
        for key, label, width in [('address', 'Адрес', 325), ('source', 'Источник', 265),
                                   ('kind', 'Тип', 150)]:
            self.address_view_table.heading(key, text=label)
            self.address_view_table.column(key, width=width, minwidth=80, anchor='w')
        scroll = ctk.CTkScrollbar(table, orientation='vertical', command=self.address_view_table.yview)
        scroll.pack(side='right', fill='y')
        self.address_view_table.configure(yscrollcommand=scroll.set)
        self.address_view_table.pack(side='left', fill='both', expand=True)
        self.address_view_table.bind('<Control-c>', lambda _event: self.copy_view_address())
        self.address_view_status = ctk.CTkLabel(outer, text='Загрузка…', anchor='w',
                                                wraplength=770, justify='left')
        self.address_view_status.pack(fill='x')
        footer = ctk.CTkFrame(outer, fg_color='transparent')
        footer.pack(fill='x', pady=(8, 0))
        self.address_view_prev = self.flat_button(footer, '‹ Назад', lambda: self.change_address_page(-1),
                                                  width=100)
        self.address_view_prev.pack(side='left', padx=(0, 6))
        self.address_view_next = self.flat_button(footer, 'Далее ›', lambda: self.change_address_page(1),
                                                  width=100)
        self.address_view_next.pack(side='left')
        self.flat_button(footer, 'Копировать адрес', self.copy_view_address).pack(side='right')
        self.address_view_offset = 0
        self.queue_address_view(0)
        dialog.lift()

    def cancel_address_view(self):
        if self.address_view_after is not None:
            self.after_cancel(self.address_view_after)
            self.address_view_after = None
        if self.address_view_cancel is not None:
            self.address_view_cancel.set()
            self.address_view_cancel = None
        self.address_view_token = None

    def close_address_view(self):
        self.cancel_address_view()
        self.address_view_total = None
        self.close_simple_dialog('address_view_dialog')

    def refresh_address_view(self):
        if not self.alive(self.address_view_dialog):
            return
        selected = self.address_view_source.get()
        values = [ALL_ADDRESS_SOURCES, *user_lists.browser_sources(legacy.LOG_DIR)]
        self.address_view_source.configure(values=values)
        self.address_view_source.set(selected if selected in values else ALL_ADDRESS_SOURCES)
        self.queue_address_view(0)

    def queue_address_view(self, delay=220, reset=True):
        if not self.alive(self.address_view_dialog):
            return
        self.cancel_address_view()
        if reset:
            self.address_view_offset = 0
        self.address_view_total = None
        self.address_view_status.configure(text='Загрузка…')
        self.address_view_prev.configure(state='disabled')
        self.address_view_next.configure(state='disabled')
        self.address_view_after = self.after(delay, self.start_address_view)

    def start_address_view(self):
        self.address_view_after = None
        if not self.alive(self.address_view_dialog):
            return
        token = object()
        cancel = threading.Event()
        self.address_view_token = token
        self.address_view_cancel = cancel
        selected = self.address_view_source.get()
        args = (Path(legacy.BASE_DIR), Path(legacy.LOG_DIR),
                None if selected == ALL_ADDRESS_SOURCES else selected,
                self.address_view_filter.get(), self.address_view_offset)
        def worker():
            try:
                result = user_lists.browse_page(*args, cancelled=cancel.is_set)
                if result is not None and not cancel.is_set():
                    self.address_view_events.put((token, result, None))
            except Exception as error:
                if not cancel.is_set():
                    self.address_view_events.put((token, None, str(error)))
        threading.Thread(target=worker, daemon=True, name='KitsuneAddressView').start()

    def poll_address_view(self):
        try:
            while True:
                token, result, error = self.address_view_events.get_nowait()
                if token is not self.address_view_token or not self.alive(self.address_view_dialog):
                    continue
                self.address_view_cancel = None
                if error is not None:
                    self.address_view_status.configure(text='Не удалось загрузить список: ' + error)
                    continue
                if result.total and self.address_view_offset >= result.total:
                    self.address_view_offset = ((result.total - 1) // user_lists.VIEW_PAGE_SIZE) * user_lists.VIEW_PAGE_SIZE
                    self.queue_address_view(0, reset=False)
                    continue
                self.address_view_table.delete(*self.address_view_table.get_children())
                for item in result.rows:
                    kind = 'Домен' if item.kind == 'domain' else 'IP / CIDR'
                    if item.excluded:
                        kind += ' · исключение'
                    self.address_view_table.insert('', 'end', values=(item.value, item.source, kind))
                self.address_view_table.yview_moveto(0)
                self.address_view_total = result.total
                first = self.address_view_offset + 1 if result.total else 0
                last = self.address_view_offset + len(result.rows) if result.total else 0
                message = f'{first}–{last} из {result.total} записей'
                if result.unavailable:
                    message += ' · Не прочитаны: ' + ', '.join(result.unavailable)
                self.address_view_status.configure(text=message)
                self.address_view_prev.configure(state='normal' if self.address_view_offset else 'disabled')
                self.address_view_next.configure(state='normal' if last < result.total else 'disabled')
        except queue.Empty:
            pass

    def change_address_page(self, direction):
        if self.address_view_total is None:
            return
        offset = self.address_view_offset + direction * user_lists.VIEW_PAGE_SIZE
        if 0 <= offset < self.address_view_total:
            self.address_view_offset = offset
            self.queue_address_view(0, reset=False)

    def copy_view_address(self):
        selection = self.address_view_table.selection()
        if selection:
            address = self.address_view_table.item(selection[0], 'values')[0]
            self.clipboard_clear()
            self.clipboard_append(address)

    def rules_dirty(self):
        return (self.rules_text() != self.rules_saved_text
                or bool(self.rules_entry.get().strip()))

    def close_user_lists(self):
        if self.rules_dirty() and not messagebox.askyesno(
                legacy.APP_NAME, 'Закрыть без сохранения изменений?',
                parent=self.user_lists_dialog, default='no'):
            return
        self.close_simple_dialog('user_lists_dialog')

    def change_rules_scope(self, value):
        name = None if value == ALL_RULES else value
        old_value = self.rules_scope or ALL_RULES
        if name == self.rules_scope:
            return
        if self.rules_apply:
            self.rules_scope_menu.set(old_value)
            self.rules_message('Дождись завершения применения списков.')
            return
        if self.rules_dirty() and not messagebox.askyesno(
                legacy.APP_NAME, 'Переключить список без сохранения изменений?',
                parent=self.user_lists_dialog, default='no'):
            self.rules_scope_menu.set(old_value)
            return
        try:
            entries = user_lists.load_scope(legacy.LOG_DIR, name)
        except (OSError, ValueError) as error:
            self.rules_scope_menu.set(old_value)
            self.rules_message(str(error))
            return
        self.rules_scope = name
        self.rules_acknowledged.clear()
        self.rules_scope_menu.set(value)
        self.show_rules(entries)
        self.rules_saved_text = user_lists.serialize(entries)
        self.rules_entry.delete(0, 'end')
        self.rules_search.delete(0, 'end')
        self.rules_message('Адресов в списке: ' + str(len(entries)))

    def rules_text(self):
        return self.rules_box.get('1.0', 'end-1c')

    def show_rules(self, entries):
        self.rules_box.delete('1.0', 'end')
        self.rules_box.insert('1.0', user_lists.serialize(entries))

    def rules_message(self, message):
        if self.alive(self.user_lists_dialog):
            self.rules_status.configure(text=message)

    @staticmethod
    def describe_list_hits(hits, limit=3):
        parts = [f'{hit.source}: {hit.value}' + (' (исключение)' if hit.excluded else '')
                 for hit in hits[:limit]]
        if len(hits) > limit:
            parts.append(f'ещё {len(hits) - limit}')
        return '; '.join(parts)

    def lookup_rules(self, entries):
        self.rules_message('Проверка подключённых списков…')
        return user_lists.lookup_existing(legacy.BASE_DIR, legacy.LOG_DIR, entries, self.rules_scope)

    def confirm_new_rules(self, entries):
        """Warn once for newly added entries, including imported and directly edited rows."""
        pending = [entry for entry in entries if entry not in self.rules_acknowledged]
        if not pending:
            return ''
        matches, unavailable = self.lookup_rules(pending)
        note = ' Не все исходные списки удалось проверить.' if unavailable else ''
        if matches:
            details = []
            for entry, hits in list(matches.items())[:5]:
                details.append(f'{entry[1]} — {self.describe_list_hits(hits, 2)}')
            if len(matches) > 5:
                details.append(f'Ещё совпадений: {len(matches) - 5}.')
            prompt = ('Адрес уже присутствует или входит в найденную подсеть/домен.\n\n'
                      + '\n'.join(details)
                      + '\n\nИсходные файлы не изменятся. Добавить в «Мои адреса» всё равно?')
            if unavailable:
                prompt += '\n\nНе все исходные списки удалось проверить.'
            if not messagebox.askyesno(legacy.APP_NAME, prompt, parent=self.user_lists_dialog, default='no'):
                self.rules_message('Добавление отменено.')
                return None
            self.rules_acknowledged.update(matches)
        return note

    def find_user_address(self):
        query = self.rules_search.get().strip().lower()
        if not query:
            return
        try:
            entry = user_lists.normalize(query)
        except ValueError:
            entry = None
        lines = self.rules_text().splitlines()
        start = int(self.rules_box.index('insert').split('.')[0])
        own_match = ''
        for number in list(range(start, len(lines))) + list(range(min(start, len(lines)))):
            line = lines[number]
            if entry is not None:
                try:
                    matched = user_lists.normalize(line) == entry
                except ValueError:
                    matched = False
                offset, length = (0, len(line)) if matched else (-1, 0)
            else:
                offset, length = line.lower().find(query), len(query)
            if offset >= 0:
                first, last = f'{number + 1}.{offset}', f'{number + 1}.{offset + length}'
                self.rules_box.focus_set()
                self.rules_box.tag_remove('sel', '1.0', 'end')
                self.rules_box.tag_add('sel', first, last)
                self.rules_box.mark_set('insert', last)
                self.rules_box.see(first)
                own_match = f'Найдено: Мои адреса, строка {number + 1}.'
                break
        if entry is None:
            self.rules_message(own_match or 'Введите полный домен, IP или CIDR для поиска в списках движка.')
            return
        matches, unavailable = self.lookup_rules([entry])
        found = matches.get(entry, [])
        parts = [own_match] if own_match else []
        if found:
            parts.append('Найдено: ' + self.describe_list_hits(found))
        if not parts:
            parts.append('Адрес не найден в проверенных списках.')
        if unavailable:
            parts.append('Не удалось проверить: ' + ', '.join(unavailable))
        self.rules_message('\n'.join(parts))

    def add_user_address(self):
        try:
            entry = user_lists.normalize(self.rules_entry.get())
            entries = user_lists.parse(self.rules_text())
            if entry in entries:
                self.rules_message('Адрес уже есть в этом списке.')
                return
            updated = user_lists.merge(entries, [entry])
            note = self.confirm_new_rules([entry])
            if note is None:
                self.rules_entry.delete(0, 'end')
                return
            self.show_rules(updated)
            self.rules_entry.delete(0, 'end')
            self.rules_message('Адрес добавлен. Нажми «Сохранить и применить».' + note)
        except (OSError, ValueError) as error:
            self.rules_message(str(error))

    def import_user_addresses(self):
        source = filedialog.askopenfilename(parent=self.user_lists_dialog, filetypes=[('TXT', '*.txt')])
        if not source:
            return
        try:
            previous = user_lists.parse(self.rules_text())
            entries = user_lists.merge(previous, user_lists.parse(user_lists.read_text(source)))
            previous_set = set(previous)
            note = self.confirm_new_rules([entry for entry in entries if entry not in previous_set])
            if note is None:
                return
            self.show_rules(entries)
            self.rules_message(f'Подготовлено адресов: {len(entries)}. Сохрани изменения.' + note)
        except (OSError, ValueError) as error:
            self.rules_message(str(error))

    def export_user_addresses(self):
        try:
            entries = user_lists.parse(self.rules_text())
            target = filedialog.asksaveasfilename(parent=self.user_lists_dialog, defaultextension='.txt',
                                                  filetypes=[('TXT', '*.txt')])
            if target:
                if Path(target).resolve() in { (legacy.LOG_DIR / n).resolve() for n in
                        (user_lists.RULES_NAME, user_lists.PROFILES_NAME, user_lists.DOMAINS_NAME, user_lists.IPS_NAME) }:
                    raise ValueError('Выбери другой файл для экспорта.')
                legacy.engine_core.atomic_write(Path(target), user_lists.serialize(entries).encode('utf-8'))
                self.rules_message('Список экспортирован.')
        except (OSError, ValueError) as error:
            self.rules_message(str(error))

    def apply_user_addresses(self):
        if (self.engine_operation or self.identity_busy or self.closing
                or self.rules_apply or self.app_state in (State.STARTING, State.STOPPING)
                or (self.group.job is not None and self.app_state is not State.ACTIVE)):
            self.rules_message('Дождись завершения текущей операции.')
            return
        try:
            scope = self.rules_scope
            previous = user_lists.load_scope(legacy.LOG_DIR, scope)
            entries = user_lists.parse(self.rules_text())
            if self.rules_entry.get().strip():
                entries = user_lists.merge(entries, [user_lists.normalize(self.rules_entry.get())])
            if entries == previous:
                self.show_rules(entries)
                self.rules_saved_text = user_lists.serialize(entries)
                self.rules_entry.delete(0, 'end')
                self.rules_message('Нет изменений.')
                return
            previous_set = set(previous)
            note = self.confirm_new_rules([entry for entry in entries if entry not in previous_set])
            if note is None:
                return
            # Every scope is validated before any data is written.
            user_lists.save_scope(legacy.LOG_DIR, scope, entries)
            self.refresh_address_view()
            self.rules_acknowledged.clear()
            self.cancel_rules_recovery()
            self.show_rules(entries)
            self.rules_saved_text = user_lists.serialize(entries)
            self.rules_entry.delete(0, 'end')
            active = self.group.job is not None and (scope is None or scope == self.current_preset)
            if active:
                self.cancel_restart()
                self.rules_apply = (scope, previous, self.current_preset)
                self.pending = Path(self.current_preset)
                self.rules_message('Списки сохранены. Перезапуск стратегии…' + note)
                try:
                    self.begin_stop()
                except Exception:
                    self.pending = None
                    self.set_state(State.ERROR, 'Не удалось перезапустить стратегию.')
            else:
                self.rules_message('Сохранено. Адреса будут подключены при запуске соответствующей стратегии.' + note)
        except (OSError, ValueError) as error:
            self.rules_message(str(error))

    def cancel_rules_recovery(self):
        if self.rules_recovery_after is not None:
            self.after_cancel(self.rules_recovery_after)
            self.rules_recovery_after = None

    def recover_user_addresses(self, name):
        self.rules_recovery_after = None
        if (self.closed or self.closing or self.group.job is not None or self.app_state is not State.ERROR
                or self.engine_operation or self.identity_busy):
            return
        try:
            self.launch(Path(name))
        except Exception as error:
            self.set_state(State.ERROR, str(error))

    def open_diagnostics(self):
        if self.alive(self.diagnostic_dialog):
            self.show_tool_dialog(self.diagnostic_dialog)
            return
        try:
            super().open_diagnostics(deferred=True)
            header = self.diag_log_title.master
            self.flat_button(header, 'Расширенные', self.open_advanced, width=120).pack(side='right', padx=8)
            self.show_tool_dialog(self.diagnostic_dialog, opening=True)
        except Exception:
            self.close_simple_dialog('diagnostic_dialog')
            raise

    def open_advanced(self):
        if self.alive(self.advanced_dialog):
            self.advanced_dialog.lift()
            return
        dialog = self.window('Kitsune — расширенная диагностика', '650x710')
        self.advanced_dialog = dialog
        dialog.protocol('WM_DELETE_WINDOW', self.close_advanced)
        outer = self.scroll_panel(dialog, 650, 710)
        ctk.CTkLabel(outer, text='Сервисы и диагностика', font=self.font_title).pack(anchor='w')
        self.metrics_label = ctk.CTkLabel(outer, text='', anchor='w', justify='left', wraplength=580)
        self.metrics_label.pack(fill='x', pady=8)
        self.service_menu = ctk.CTkOptionMenu(outer, values=list(runtime.SERVICES), command=self.refresh_profile,
                                               fg_color='#282828', button_color='#404040')
        self.service_menu.pack(fill='x', pady=5)
        self.profile_label = ctk.CTkLabel(outer, text='', anchor='w')
        self.profile_label.pack(fill='x')
        self.https_label = ctk.CTkLabel(outer, text='', anchor='w', justify='left', wraplength=565)
        self.https_label.pack(fill='x')
        for title, action in [('Сохранить текущую стратегию для сервиса', self.save_service_profile),
                              ('Выбрать сохранённую стратегию', self.use_service_profile),
                              ('Проверить HTTPS и задержку', self.request_service_probe)]:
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
        maintenance = ctk.CTkFrame(outer, fg_color='transparent')
        maintenance.pack(fill='x', pady=4)
        self.flat_button(maintenance, 'Проверить целостность движка', self.request_engine_integrity).pack(
            side='left', fill='x', expand=True, padx=(0, 4))
        self.flat_button(maintenance, 'Удалить старый архив…', self.request_archive_cleanup).pack(
            side='left', fill='x', expand=True)
        self.flat_button(outer, 'Диагностика игрового процесса', self.open_game_diagnostics).pack(fill='x', pady=4)
        self.refresh_profile()
        self.update_metrics()
        dialog.lift()

    def close_advanced(self):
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

        self.refresh_https()

    def refresh_https(self):
        if not self.alive(self.advanced_dialog):
            return
        service = self.service_menu.get()
        check = self.service_checks.get(service)
        if not check:
            status = 'нет результата'
        elif check[0] != self.engine_generation:
            status = 'результат устарел, повтори проверку'
        else:
            status = check[1]
        self.https_label.configure(text=f'HTTPS · {service} · {status}')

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
        if name not in self.presets or self.engine_operation:
            self.result('Профиль недоступен или выполняется автоподбор.')
            return
        if self.choose_strategy(name):
            self.result(f'Выбрано: {name}')
        else:
            self.result('Дождись завершения переключения стратегии.')

    def request_service_probe(self):
        if self.probe_busy:
            return
        self.probe_busy = True
        self.service_generation = self.engine_generation
        service = self.service_menu.get()
        self.result('Проверка HTTPS…')
        threading.Thread(target=self.worker_probe, args=(service,), daemon=True).start()

    def worker_probe(self, service):
        try:
            result = runtime.probe_service(service)
        except Exception as error:
            result = runtime.ProbeResult(None, None, str(error)[:150])
        self.telemetry.put((service, result))

    def engine_busy(self):
        return (self.group.job is not None or self.pending is not None
                or self.closing or self.closed or self.engine_operation or self.identity_busy
                or self.app_state in (State.STARTING, State.STOPPING))

    def poll_advanced(self):
        if self.closed:
            return
        self.poll_address_view()
        try:
            while True:
                service, result = self.telemetry.get_nowait()
                self.probe_busy = False
                if self.service_generation == self.engine_generation:
                    detail = f"{time.strftime('%H:%M:%S')} · {result.describe()}"
                    self.service_checks[service] = (self.engine_generation, detail)
                    self.journal(f'{service}: {detail}')
                    self.result('Проверка завершена. HTTPS не подтверждает работу видео, голоса или игры.')
                else:
                    self.result('Состояние движка изменилось. Повтори проверку HTTPS.')
                self.refresh_https()
        except queue.Empty:
            pass
        try:
            while True:
                result, changed = self.update_events.get_nowait()
                self.engine_operation = False
                if changed:
                    try:
                        legacy.BASE_DIR, legacy.ENGINE_CONFIG_ERROR = legacy.resolve_engine_dir(legacy.APP_DIR)
                        self.refresh_strategies()
                        self.set_state(State.IDLE)
                    except (OSError, ValueError, RuntimeError) as error:
                        self.presets = []
                        self.selected_preset = None
                        self.update_strategy_preview()
                        self.set_state(State.ERROR, str(error))
                        result = str(error)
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
            if self.alive(self.advanced_dialog) and time.monotonic() >= self.next_metrics:
                self.next_metrics = time.monotonic() + 2
                self.update_metrics()
        except Exception as error:
            legacy.logger.exception('Advanced operation failed')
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
        self.metrics_label.configure(text=f'Процесс движка: {self.app_state.value[0]} · RAM: {memory}\n{self.native_identity}\n{self.last_diagnostic}')

    def set_state(self, state, detail=''):
        super().set_state(state, detail)
        if state is State.ACTIVE and legacy.BASE_DIR == legacy.APP_DIR / 'engine':
            try:
                self.started_engine = legacy.BASE_DIR.stat()
            except OSError:
                self.started_engine = None
        elif state in (State.STARTING, State.ERROR):
            self.started_engine = None
        self.last_diagnostic = runtime.diagnose(detail) if state is State.ERROR else ''
        if self.alive(self.advanced_dialog):
            self.refresh_https()
            self.update_metrics()
        if self.rules_apply and state is State.ERROR:
            scope, previous, name = self.rules_apply
            self.rules_apply = None
            try:
                user_lists.save_scope(legacy.LOG_DIR, scope, previous)
                self.refresh_address_view()
                if self.alive(self.user_lists_dialog) and self.rules_scope == scope:
                    if not self.rules_dirty():
                        self.show_rules(previous)
                    self.rules_saved_text = user_lists.serialize(previous)
                self.rules_message('Ошибка применения. Предыдущий список восстановлен.')
                if self.group.job is None and not self.closing:
                    self.cancel_rules_recovery()
                    self.rules_recovery_after = self.after(200, lambda: self.recover_user_addresses(name))
            except (OSError, ValueError) as error:
                self.rules_message('Ошибка восстановления: ' + str(error))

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
        if (self.rules_apply and self.app_state is State.ACTIVE and self.active_since is not None
                and legacy.time.monotonic() >= self.active_since + legacy.DLL_RETRY_WINDOW):
            self.rules_apply = None
            self.rules_message('Движок запущен с новыми списками. Проверь доступность вручную.')
        if (previous is State.ACTIVE and self.app_state is State.ERROR and self.group.job is None
                and self.auto_restart and not self.engine_operation and not self.identity_busy and not self.closing and not self.closed
                and self.rules_recovery_after is None and name in self.presets and self.retry_budget.permit(time.monotonic())):
            self.retry_after = self.after(3000, lambda: self.restart_owned(name))
            self.journal("Автоперезапуск: " + name)
            if self.preferences.settings["tray_notifications"]:
                self.tray.notify("Kitsune: запланирован автоперезапуск")

    def restart_owned(self, name):
        self.retry_after = None
        if (not self.closed and not self.closing and self.auto_restart and not self.engine_operation and not self.identity_busy
                and self.app_state is State.ERROR and self.group.job is None and name in self.presets):
            try:
                self.launch(Path(name))
            except Exception as error:
                self.set_state(State.ERROR, str(error))

    def start_bat(self):
        self.cancel_rules_recovery()
        self.cancel_restart()
        if self.engine_operation or self.identity_busy:
            self.result("Дождись завершения операции с движком.")
        elif self.rules_apply:
            self.result('Дождись проверки запуска с новыми списками.')
        else:
            super().start_bat()

    def stop_bat(self):
        self.cancel_rules_recovery()
        self.rules_apply = None  # Manual stop keeps saved rules for the next launch.
        self.cancel_restart()
        super().stop_bat()

    def settings_files(self):
        return {'preferences': legacy.PREFERENCES_PATH, 'profiles': self.profiles_path,
                'service_history': self.history_path,
                'user_rules': legacy.LOG_DIR / user_lists.RULES_NAME,
                'user_strategy_rules': legacy.LOG_DIR / user_lists.PROFILES_NAME,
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
        if self.engine_busy():
            self.result('Останови движок перед восстановлением настроек.')
            return
        path = filedialog.askopenfilename(parent=self.advanced_dialog, filetypes=[('Kitsune backup', '*.json')])
        if path and messagebox.askyesno(legacy.APP_NAME, 'Восстановить настройки? Новые копии удаляют настройки, отсутствовавшие при сохранении. Старые копии дополняют текущие настройки.', parent=self.advanced_dialog):
            try:
                if self.engine_busy():
                    self.result('Состояние изменилось. Сначала останови движок.')
                    return
                self.cancel_restart()
                self.cancel_rules_recovery()
                runtime.restore_settings(path, self.settings_files())
                self.preferences = legacy.StrategyPreferences()
                self.selected_preset = None  # Apply the restored selection on refresh.
                self.service_profiles = runtime.load_profiles(self.profiles_path, legacy.STRATEGY_COMMANDS)
                self.refresh_strategies()
                self.refresh_profile()
                self.close_simple_dialog('user_lists_dialog')
                self.refresh_address_view()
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

    def can_connect_engine(self):
        return not self.engine_busy() and super().can_connect_engine()

    def request_native_identity(self):
        if self.identity_busy or self.engine_operation or self.pending is not None or self.group.job is not None:
            self.result('Сначала останови движок и заверши текущие операции.')
            return
        if legacy.BASE_DIR.resolve() != (legacy.APP_DIR / 'engine').resolve():
            self.result('Проверка версии доступна для встроенного движка.')
            return
        self.cancel_restart()
        self.identity_busy = True
        self.result('Чтение версии ядра…')
        root = legacy.BASE_DIR
        program = root / 'bin' / 'winws2.exe'
        def worker():
            try:
                legacy.validate_launch_engine(root)
                args = dict(cwd=program.parent, capture_output=True, timeout=8,
                            creationflags=legacy.subprocess.CREATE_NO_WINDOW)
                result = legacy.subprocess.run([str(program), '--kitsune-info'], **args)
                if result.returncode == 0:
                    identity = runtime.decode_native_info(result.stdout.decode('utf-8').strip())
                else:
                    if result.returncode & 0xFFFFFFFF == legacy.STATUS_DLL_INIT_FAILED:
                        raise RuntimeError('Ошибка инициализации DLL (0xC0000142)')
                    legacy.validate_launch_engine(root)
                    result = legacy.subprocess.run([str(program), '--version'], **args)
                    if result.returncode != 0:
                        raise RuntimeError(f'Код чтения версии: {result.returncode}')
                    identity = result.stdout.decode('utf-8', errors='replace').strip().splitlines()[0][:150]
            except Exception as error:
                identity = 'Не удалось прочитать версию: ' + str(error)[:120]
            self.identity_events.put(identity)
        threading.Thread(target=worker, daemon=True).start()

    def can_change_engine(self):
        if self.engine_operation or self.identity_busy or self.pending is not None or self.group.job is not None or self.closing or self.alive(self.engine_settings_dialog):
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

    def request_engine_integrity(self):
        if self.engine_operation or self.identity_busy:
            self.result('Дождись завершения текущей проверки.')
            return

        def verify():
            root = legacy.BASE_DIR
            engine_updates.check_candidate(root)
            if engine_updates.verify_engine_integrity(root):
                return 'Проверка пройдена: структура, Windows x64 и SHA-256 файлов движка.'
            return 'Структура и Windows x64 проверены. Контрольные суммы для этой установки отсутствуют.'

        self.run_engine_operation(verify)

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
        if not messagebox.askyesno(legacy.APP_NAME, 'Устанавливай только доверенный движок. Текущая версия станет резервной, более старая останется в отдельной папке и займёт место на диске. Продолжить?', parent=self.advanced_dialog):
            return
        if self.can_change_engine():
            self.run_engine_operation(engine_updates.install_update, legacy.APP_DIR, path, expected.strip())

    def request_archive_cleanup(self):
        if not self.can_change_engine():
            return
        dialog = self.advanced_dialog
        root = legacy.APP_DIR
        if not any(root.glob('.kitsune-engine-archive-*')):
            self.result('Старых архивов движка нет.')
            return
        if self.started_engine is None:
            self.result('Перед очисткой запусти встроенный движок, дождись активного статуса и останови его.')
            return
        selected = filedialog.askdirectory(parent=dialog, initialdir=str(root), mustexist=True,
                                          title='Выберите старую папку .kitsune-engine-archive-…')
        if not selected or self.advanced_dialog is not dialog or not self.alive(dialog):
            return
        try:
            identity = engine_updates.archive_identity(root, selected)
        except (ValueError, OSError) as error:
            self.result(str(error))
            return
        prompt = (f'Удалить архив со всеми файлами, включая старые списки и настройки?\n\n{selected}\n\n'
                  'Kitsune запросит перенос в корзину Windows. Если корзина недоступна, '
                  'удаление может быть необратимым. Копия для отката сохранится.')
        if not messagebox.askyesno(legacy.APP_NAME, prompt, default='no', parent=dialog):
            return
        if self.advanced_dialog is dialog and self.alive(dialog) and self.can_change_engine():
            self.run_engine_operation(engine_updates.recycle_archive, root, selected, identity, self.started_engine)

    def request_engine_rollback(self):
        if self.can_change_engine() and messagebox.askyesno(legacy.APP_NAME, 'Вернуть предыдущую копию движка и её настройки?', parent=self.advanced_dialog):
            if self.can_change_engine():
                self.run_engine_operation(engine_updates.rollback, legacy.APP_DIR)

    def run_engine_operation(self, action, *args):
        self.cancel_restart()
        if action in (engine_updates.install_update, engine_updates.rollback):
            self.started_engine = None
        self.engine_operation = True
        self.result('Обработка движка… не закрывай Kitsune.')
        def worker():
            try:
                result = action(*args) or 'Операция завершена. Проверь запуск движка.'
                changed = action in (engine_updates.install_update, engine_updates.rollback)
            except Exception as error:
                legacy.logger.exception('Engine update/rollback failed')
                result = str(error)
                changed = False
            self.update_events.put((result, changed))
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
        self.close_address_view()
        self.cancel_rules_recovery()
        self.cancel_restart()
        self.close_game_diagnostics()
        self.close_simple_dialog('user_lists_dialog')
        self.close_simple_dialog('history_dialog')
        self.close_simple_dialog('advanced_dialog')
        super().destroy_app()


if __name__ == '__main__':
    # Reuse the original elevation, single instance, Job Object and shutdown flow.
    if not getattr(legacy.sys, 'frozen', False) and not legacy.ctypes.windll.shell32.IsUserAnAdmin():
        messagebox.showerror(legacy.APP_NAME, 'Для запуска исходников открой терминал от администратора.')
    else:
        legacy.EliteLauncher = KitsuneApp
        legacy.main()
