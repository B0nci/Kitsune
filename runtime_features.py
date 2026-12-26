"""Kitsune 3.7 runtime helpers; no privileged process calls in this module."""
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import time
import urllib.error
import urllib.request

from engine_core import atomic_write

def redact_user_profile(text):
    profiles = {str(Path.home()), os.environ.get("USERPROFILE", "")}
    for profile in sorted(profiles - {""}, key=len, reverse=True):
        parts = re.split(r"[/\\]+", profile.rstrip("/\\"))
        if len(parts) < 2:
            continue
        pattern = r"[/\\]+".join(map(re.escape, parts))
        text = re.sub(pattern + r"(?=$|[/\\\s'\"…])", "<USERPROFILE>", text, flags=re.IGNORECASE)
    return text


def compact_engine_log(content):
    """Collapse repeat list-loading messages, retaining every launch and other output."""
    pattern = re.compile(
        r"^Loading (?:hostlist|ipset) /lists/[^\n]+\n"
        r"loading plain text list\n"
        r"Loaded \d+ (?:hosts|ip/subnets) from /lists/[^\n]+$",
        re.MULTILINE,
    )
    seen = set()

    def replace_repeat(match):
        block = match.group()
        if block in seen:
            return f"[Повтор загрузки списка: {block.splitlines()[0].split('/lists/', 1)[1]}]"
        seen.add(block)
        return block

    return pattern.sub(replace_repeat, content)


def save_diagnostic_report(destination, summary, launcher_log, engine_log, *, share=False):
    """Export the current logs and retained rotations in chronological order."""
    destination = Path(destination)
    logs = (
        launcher_log.with_suffix(".log.2"),
        launcher_log.with_suffix(".log.1"),
        launcher_log,
        engine_log.with_suffix(".log.1"),
        engine_log,
    )
    if any(destination.resolve() == log.resolve() for log in logs):
        raise ValueError("Выберите отдельный файл для отчёта.")

    sections = [
        summary,
        "Приватность: путь к профилю Windows скрывается. Домены, IP-адреса "
        "и другие локальные пути могут остаться. Проверьте отчёт перед публикацией.",
    ]
    engine_launches = []
    states = []
    for log in logs:
        try:
            content = log.read_text(encoding="utf-8", errors="replace")
            if not content.strip():
                content = "(журнал пуст)"
        except FileNotFoundError:
            content = "(файл отсутствует)"
        except OSError as error:
            content = f"(журнал недоступен: {error.strerror})"
        if log in logs[:3]:
            states.extend(re.findall(
                r"^(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}),\d{3} \| INFO \| "
                r"State: (IDLE|STARTING|ACTIVE|STOPPING|ERROR) \|",
                content, re.MULTILINE,
            ))
        if log in logs[-2:]:
            starts = re.findall(r"^--- \d{4}-\d{2}-\d{2}T[^\n]+ ---$", content, re.MULTILINE)
            engine_launches.extend(starts)
            content = compact_engine_log(content)
        sections.append(f"=== {log.name} ===\n{content.rstrip()}")
    recent = "\n".join(engine_launches[-10:]) or "(нет записей о запусках)"
    sections.insert(2, "=== Последние запуски движка ===\n" + recent)
    labels = {"IDLE": "Ожидание", "STARTING": "Запуск", "ACTIVE": "Активен",
              "STOPPING": "Остановка", "ERROR": "Ошибка"}
    timeline = "\n".join(f"{stamp} · {labels[state]}" for stamp, state in states[-50:])
    timeline = "=== Хронология состояния ===\n" + (timeline or "(нет записей)")
    if share:
        timestamps = [entry.split(" | ", 1)[0][4:] for entry in engine_launches[-10:]]
        timestamps = [stamp for stamp in timestamps if re.fullmatch(
            r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}", stamp
        )]
        sections = [summary, "Отчёт для отправки. Включены только сводка, "
                    "время запусков и состояния лаунчера.", timeline,
                    "=== Последние запуски движка ===\n" + ("\n".join(timestamps) or "(нет записей о запусках)")]
    else:
        sections.insert(2, timeline)
    report = redact_user_profile("\n\n".join(sections) + "\n")
    atomic_write(destination, report.encode("utf-8-sig"))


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
