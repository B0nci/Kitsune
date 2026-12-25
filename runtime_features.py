"""Kitsune 3.7 runtime helpers; no privileged process calls in this module."""
from dataclasses import dataclass
import json
from pathlib import Path
import time
import urllib.error
import urllib.request

from engine_core import atomic_write

SERVICES = {
    "YouTube": "https://www.youtube.com/",
    "Discord": "https://discord.com/",
    "Игры (Steam)": "https://store.steampowered.com/",
}

@dataclass(frozen=True)
class ProbeResult:
    status: int | None
    ms: int | None
    error: str = ""

    @property
    def reachable(self):
        return self.status is not None and 200 <= self.status < 400

    def describe(self):
        if self.status is None:
            return f"Нет HTTPS-ответа: {self.error}"
        return f"HTTP {self.status} · {self.ms} мс"

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def probe_service(service, timeout=5):
    url = SERVICES[service]
    start = time.monotonic()
    status = None
    try:
        opener = urllib.request.build_opener(NoRedirect())
        with opener.open(urllib.request.Request(url, method="HEAD"), timeout=timeout) as response:
            status = response.status
    except urllib.error.HTTPError as error:
        status = error.code
        error.close()
    except (OSError, ValueError) as error:
        return ProbeResult(None, None, str(error)[:150])
    return ProbeResult(status, round((time.monotonic() - start) * 1000))


def best_strategy(results):
    """Only compare successful HTTP responses; not proof of streaming or gameplay."""
    eligible = [(name, result.ms) for name, result in results if result.reachable and result.ms is not None]
    return min(eligible, key=lambda row: row[1])[0] if eligible else None


class RestartBudget:
    """Bound the number of automatic restarts in a rolling time window."""
    def __init__(self, maximum=2, window=120):
        self.maximum, self.window = maximum, window
        self.attempts = []

    def permit(self, now):
        self.attempts = [stamp for stamp in self.attempts if 0 <= now - stamp < self.window]
        if len(self.attempts) >= self.maximum:
            return False
        self.attempts.append(now)
        return True


def diagnose(detail):
    value = detail.casefold()
    if "desync function" in value and "does not exist" in value:
        return "Lua-функция не найдена: проверьте совместимость файлов движка."
    if "код: 87" in value or "invalid parameter" in value:
        return "Некорректный параметр запуска: проверьте стратегию и версию движка."
    if "access denied" in value or "отказано в доступе" in value:
        return "Недостаточно прав или доступ заблокирован защитным ПО."
    if "windivert" in value:
        return "Ошибка WinDivert: проверьте журнал, драйвер и конфликты."
    if "внешний конфликт" in value:
        return "Закройте конфликтующий экземпляр вручную; Kitsune не завершает внешние процессы."
    return "Подробная причина находится в журнале движка."


def load_profiles(path, allowed):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            return {}
        return {key: value for key, value in data.items()
                if key in SERVICES and isinstance(value, str) and value in allowed}
    except (OSError, ValueError):
        return {}


def save_profiles(path, profiles, allowed):
    if any(key not in SERVICES or not isinstance(value, str) or value not in allowed
           for key, value in profiles.items()):
        raise ValueError("Некорректный профиль")
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    atomic_write(path, json.dumps(profiles, ensure_ascii=False, indent=2).encode("utf-8"))


def backup_settings(destination, files):
    """Backup only explicitly supplied settings, not executable or Lua files."""
    data = {}
    for key, path in files.items():
        path = Path(path)
        if path.is_file():
            if path.stat().st_size > 1_000_000:
                raise ValueError("Файл настроек слишком велик")
            data[key] = path.read_text(encoding="utf-8")
    destination = Path(destination)
    if destination.resolve() in {Path(path).resolve() for path in files.values()}:
        raise ValueError("Копия не должна заменять исходные настройки")
    destination.parent.mkdir(parents=True, exist_ok=True)
    atomic_write(destination, json.dumps({"schema": 1, "files": data}, ensure_ascii=False).encode("utf-8"))


def restore_settings(source, files):
    source = Path(source)
    if source.stat().st_size > 6_000_000:
        raise ValueError("Резервная копия слишком велика")
    document = json.loads(source.read_text(encoding="utf-8"))
    if not isinstance(document, dict) or document.get("schema") != 1:
        raise ValueError("Неизвестный формат резервной копии")
    data = document.get("files")
    if not isinstance(data, dict) or not data.keys() <= files.keys():
        raise ValueError("Недопустимый файл в резервной копии")
    if any(not isinstance(value, str) or len(value.encode("utf-8")) > 1_000_000 for value in data.values()):
        raise ValueError("Некорректные данные настроек")
    for key, expected in (('preferences', dict), ('profiles', dict), ('service_history', list)):
        if key in data:
            try:
                parsed = json.loads(data[key])
            except ValueError as error:
                raise ValueError(f'Некорректный JSON: {key}') from error
            if not isinstance(parsed, expected):
                raise ValueError(f'Некорректный формат: {key}')
    if 'user_rules' in data or 'user_strategy_rules' in data:
        import user_lists
        def rules_text(key):
            if key in data:
                return data[key]
            return user_lists.read_text(files[key]) if key in files else ''
        common = user_lists.parse(rules_text('user_rules'))
        profiles = user_lists.parse_profiles(rules_text('user_strategy_rules'))
        user_lists.validate_totals(common, profiles)
    previous = {}
    try:
        for key, value in data.items():
            path = Path(files[key])
            previous[path] = path.read_bytes() if path.exists() else None
            path.parent.mkdir(parents=True, exist_ok=True)
            atomic_write(path, value.encode("utf-8"))
    except OSError:
        for path, old in previous.items():
            if old is None:
                path.unlink(missing_ok=True)
            else:
                atomic_write(path, old)
        raise


def load_history(path):
    path = Path(path)
    try:
        if path.stat().st_size > 256_000:
            return []
        data = json.loads(path.read_text(encoding='utf-8'))
        if not isinstance(data, list):
            return []
        return [entry for entry in data[-100:] if isinstance(entry, dict)
                and type(entry.get('time')) in (int, float) and 0 <= entry['time'] <= 4_102_444_800
                and isinstance(entry.get('event'), str) and len(entry['event']) <= 300]
    except (OSError, ValueError):
        return []


def record_history(path, event):
    path = Path(path)
    records = load_history(path)
    records.append({'time': time.time(), 'event': str(event)[:300]})
    path.parent.mkdir(parents=True, exist_ok=True)
    atomic_write(path, json.dumps(records[-100:], ensure_ascii=False).encode('utf-8'))


def decode_native_info(output):
    """Strictly display provenance reported by the binary, not a trust assertion."""
    data = json.loads(output)
    if not isinstance(data, dict) or data.get('engine') != 'winws2' or data.get('fork') != 'Kitsune':
        raise ValueError('Неизвестный формат сведений о ядре')
    build, upstream, commit = (data.get(key) for key in ('build', 'upstream_version', 'upstream_commit'))
    if not all(isinstance(value, str) and 0 < len(value) <= 64 for value in (build, upstream, commit)):
        raise ValueError('Некорректные сведения о ядре')
    return f'Kitsune Core {build} · Zapret 2 {upstream} ({commit[:7]})'
