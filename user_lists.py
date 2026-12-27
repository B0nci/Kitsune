"""Persistent Kitsune-owned addresses; never modify a bundled or external list."""
from __future__ import annotations

import ipaddress
import json
from dataclasses import dataclass
from pathlib import Path
import re
from urllib.parse import urlsplit

from engine_core import atomic_write
from strategy_catalog import STRATEGY_COMMANDS

RULES_NAME = "user-rules.txt"
PROFILES_NAME = "user-strategy-rules.json"
DOMAINS_NAME = "user-domains.txt"
IPS_NAME = "user-ips.txt"
MAX_BYTES = 1_000_000
MAX_RULES = 5000
MAX_SOURCE_BYTES = 16_000_000
LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\Z")


def normalize(value):
    """Return (domain/ip, normalized value), without resolving DNS."""
    value = value.strip()
    if not value or any(ch.isspace() or ord(ch) < 32 or ord(ch) == 127 for ch in value):
        raise ValueError("Введите один домен, IP-адрес или CIDR.")
    if "://" in value:
        try:
            url = urlsplit(value)
            if url.scheme.lower() not in ("http", "https") or url.username or url.password or not url.hostname:
                raise ValueError
            # A URL denotes its whole host, not a path-specific rule.
            _ = url.port
            value = url.hostname
        except ValueError as error:
            raise ValueError("Некорректная HTTP/HTTPS-ссылка.") from error
    if "%" in value:
        raise ValueError("Зональные IPv6-адреса не поддерживаются.")
    try:
        if "/" in value:
            return "ip", str(ipaddress.ip_network(value, strict=True))
        return "ip", str(ipaddress.ip_address(value))
    except ValueError:
        if "/" in value or ":" in value or re.fullmatch(r"[0-9.]+", value):
            raise ValueError("Некорректный IP-адрес или CIDR.")
    try:
        domain = value.removesuffix(".").encode("idna").decode("ascii").lower()
    except UnicodeError as error:
        raise ValueError("Некорректный домен.") from error
    labels = domain.split(".")
    if len(domain) > 253 or len(labels) < 2 or not all(LABEL.fullmatch(label) for label in labels):
        raise ValueError("Некорректный домен.")
    return "domain", domain


def parse(text):
    if len(text.encode("utf-8")) > MAX_BYTES:
        raise ValueError("Список слишком велик.")
    result = []
    seen = set()
    for number, line in enumerate(text.splitlines(), 1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        try:
            entry = normalize(line)
        except ValueError as error:
            raise ValueError(f"Строка {number}: {error}") from error
        if entry not in seen:
            result.append(entry)
            seen.add(entry)
        if len(result) > MAX_RULES:
            raise ValueError(f"Максимум {MAX_RULES} адресов.")
    return result


def read_text(path):
    path = Path(path)
    try:
        with path.open("rb") as stream:
            raw = stream.read(MAX_BYTES + 1)
    except FileNotFoundError:
        return ""
    if len(raw) > MAX_BYTES:
        raise ValueError("Список слишком велик.")
    return raw.decode("utf-8-sig")


def load(directory):
    return parse(read_text(Path(directory) / RULES_NAME))


def serialize(entries):
    return "".join(value + "\n" for _, value in entries)


def save(directory, entries):
    directory = Path(directory)
    normalized = parse(serialize(entries))
    directory.mkdir(parents=True, exist_ok=True)
    atomic_write(directory / RULES_NAME, serialize(normalized).encode("utf-8"))
    return normalized



def parse_profiles(text):
    """Read named strategy-specific rules; retain entries for retired strategies."""
    if not text.strip():
        return {}
    if len(text.encode("utf-8")) > MAX_BYTES:
        raise ValueError("Файл профилей слишком велик.")
    try:
        document = json.loads(text)
    except ValueError as error:
        raise ValueError("Некорректный файл профилей адресов.") from error
    if not isinstance(document, dict):
        raise ValueError("Некорректный файл профилей адресов.")
    result = {}
    for name, rules in document.items():
        # Keys are data only; never used as file paths or engine arguments.
        if (not name.endswith(".bat") or not 1 <= len(name) <= 128
                or any(c in name for c in "/\\:\r\n") or any(ord(c) < 32 for c in name)
                or not isinstance(rules, str)):
            raise ValueError("Некорректный профиль адресов.")
        entries = parse(rules)
        if entries:
            result[name] = entries
    return result


def load_profiles(directory):
    return parse_profiles(read_text(Path(directory) / PROFILES_NAME))


def merge(common, specific):
    return parse(serialize(common) + serialize(specific))


def validate_totals(common, profiles):
    # Both inputs already passed parse(). Preserve the original pre-dedup byte limit.
    common_bytes = len(serialize(common).encode("utf-8"))
    seen = set(common)
    for entries in profiles.values():
        if common_bytes + len(serialize(entries).encode("utf-8")) > MAX_BYTES:
            raise ValueError("Список слишком велик.")
        if len(seen) + len(set(entries).difference(seen)) > MAX_RULES:
            raise ValueError(f"Максимум {MAX_RULES} адресов.")


def load_scope(directory, name=None):
    if name is None:
        return load(directory)
    return load_profiles(directory).get(name, [])


def effective_entries(directory, name):
    return merge(load(directory), load_scope(directory, name))


def save_scope(directory, name, entries):
    """Persist only the chosen scope, validating the combined limits before writing."""
    directory = Path(directory)
    entries = parse(serialize(entries))
    common = load(directory)
    profiles = load_profiles(directory)
    if name is None:
        validate_totals(entries, profiles)
        return save(directory, entries)
    if name not in STRATEGY_COMMANDS:
        raise ValueError("Неизвестная стратегия.")
    if entries:
        profiles[name] = entries
    else:
        profiles.pop(name, None)
    validate_totals(common, profiles)
    text = json.dumps({key: serialize(value) for key, value in profiles.items()},
                      ensure_ascii=False, indent=2)
    if len(text.encode("utf-8")) > MAX_BYTES:
        raise ValueError("Файл профилей слишком велик.")
    directory.mkdir(parents=True, exist_ok=True)
    atomic_write(directory / PROFILES_NAME, text.encode("utf-8"))
    return entries



@dataclass(frozen=True)
class ListHit:
    source: str
    value: str
    excluded: bool = False


LIST_OPTION = re.compile(r'--(hostlist|ipset)(-exclude)?="%LISTS%([A-Za-z0-9._-]+\.txt)"')


def source_lists(scope=None):
    """Only inspect actual list arguments in the selected strategy templates."""
    names = [scope] if scope is not None else STRATEGY_COMMANDS
    result = set()
    for name in names:
        for option, excluded, filename in LIST_OPTION.findall(STRATEGY_COMMANDS[name]):
            result.add(("domain" if option == "hostlist" else "ip", bool(excluded), filename))
    return sorted(result)



INLINE_LIST_OPTION = re.compile(r'--(hostlist|ipset)(-exclude)?-(?:domains|ip)=([^\s"]+)')
COMMON_SOURCE = "Мои адреса — общий"
INLINE_SOURCE = "Стратегии — встроенные"
VIEW_PAGE_SIZE = 300


def profile_source(name):
    return "Мои адреса — " + name


def inline_lists(scope=None):
    """Literal addresses in strategy arguments, separate from file-based lists."""
    names = [scope] if scope is not None else STRATEGY_COMMANDS
    result = set()
    for name in names:
        for option, excluded, values in INLINE_LIST_OPTION.findall(STRATEGY_COMMANDS[name]):
            for token in values.split(","):
                if token:
                    result.add(("domain" if option == "hostlist" else "ip", bool(excluded), token))
    return sorted(result)


@dataclass(frozen=True)
class AddressRow:
    value: str
    source: str
    kind: str
    excluded: bool = False


@dataclass(frozen=True)
class AddressPage:
    rows: tuple
    total: int
    unavailable: tuple


def browser_sources(directory):
    sources = [COMMON_SOURCE, INLINE_SOURCE]
    sources.extend(name for _, _, name in source_lists())
    try:
        sources.extend(profile_source(name) for name in load_profiles(directory))
    except (OSError, ValueError):
        pass
    return list(dict.fromkeys(sources))


def browse_page(engine_dir, directory, source=None, query="", offset=0,
                limit=VIEW_PAGE_SIZE, cancelled=lambda: False):
    """Stream source rows, count matches, retain only the requested page (read-only)."""
    if offset < 0 or not 1 <= limit <= 500:
        raise ValueError("Некорректная страница.")
    query = query.strip().casefold()
    if "://" in query:
        try:
            query = normalize(query)[1]
        except ValueError:
            pass
    rows, unavailable = [], []
    total = 0

    def wants(name):
        return source is None or source == name

    def add(value, filename, kind, excluded=False):
        nonlocal total
        if query and query not in value.casefold() and query not in filename.casefold():
            return
        if offset <= total < offset + limit:
            rows.append(AddressRow(value, filename, kind, excluded))
        total += 1

    try:
        if wants(COMMON_SOURCE):
            for kind, value in load(directory):
                if cancelled():
                    return None
                add(value, COMMON_SOURCE, kind)
    except (OSError, ValueError):
        unavailable.append(COMMON_SOURCE)
    try:
        if source is None or source.startswith("Мои адреса — ") and source != COMMON_SOURCE:
            for name, entries in load_profiles(directory).items():
                label = profile_source(name)
                if wants(label):
                    for kind, value in entries:
                        if cancelled():
                            return None
                        add(value, label, kind)
    except (OSError, ValueError):
        unavailable.append("Мои адреса — профили")
    if wants(INLINE_SOURCE):
        for kind, excluded, value in inline_lists():
            add(value, INLINE_SOURCE, kind, excluded)
    for kind, excluded, filename in source_lists():
        if not wants(filename):
            continue
        if cancelled():
            return None
        try:
            with (Path(engine_dir) / "lists" / filename).open("r", encoding="utf-8-sig") as stream:
                while True:
                    if cancelled():
                        return None
                    line = stream.readline(4097)
                    if not line:
                        break
                    if len(line) > 4096 and not line.endswith("\n"):
                        raise ValueError("Слишком длинная строка")
                    token = line.split("#", 1)[0].strip()
                    if token:
                        add(token, filename, kind, excluded)
        except FileNotFoundError:
            if not filename.endswith("-user.txt"):
                unavailable.append(filename)
        except (OSError, ValueError):
            unavailable.append(filename)
    return AddressPage(tuple(rows), total, tuple(unavailable))


def _lookup_keys(entries):
    """Map each possible parent domain or enclosing IP network to requested addresses."""
    keys = {"domain": {}, "ip": {}}
    for entry in entries:
        kind, value = entry
        if kind == "domain":
            labels = value.split(".")
            matches = (".".join(labels[i:]) for i in range(len(labels) - 1))
        else:
            network = ipaddress.ip_network(value)
            addr = int(network.network_address)
            bits = network.max_prefixlen
            matches = ((network.version, prefix, (addr >> (bits - prefix)) << (bits - prefix))
                       for prefix in range(network.prefixlen, -1, -1))
        for key in matches:
            keys[kind].setdefault(key, []).append(entry)
    return keys


def _match_key(kind, token):
    if kind == "domain":
        if token.startswith("*."):
            token = token[2:]
        rule_kind, value = normalize(token)
        return value if rule_kind == kind else None
    network = ipaddress.ip_network(token, strict=False)
    return (network.version, network.prefixlen, int(network.network_address))


def lookup_existing(engine_dir, directory, entries, scope=None):
    """Return read-only matches and files that could not be checked. Never resolve DNS."""
    entries = parse(serialize(entries))
    hits = {entry: [] for entry in entries}
    keys = _lookup_keys(entries)
    unavailable = []
    lists_dir = Path(engine_dir) / "lists"

    def check_line(kind, token, source, excluded):
        try:
            key = _match_key(kind, token)
        except (ValueError, UnicodeError):
            return
        for entry in keys[kind].get(key, ()):
            if kind == "domain" and token.startswith("*.") and entry[1] == key:
                continue
            if not any(hit.source == source for hit in hits[entry]):
                hits[entry].append(ListHit(source, token, excluded))

    for kind, excluded, name in source_lists(scope):
        if not keys[kind]:
            continue
        path = lists_dir / name
        try:
            with path.open("rb") as stream:
                raw = stream.read(MAX_SOURCE_BYTES + 1)
            if len(raw) > MAX_SOURCE_BYTES:
                raise ValueError("Source list too large")
            for line in raw.decode("utf-8-sig").splitlines():
                token = line.split("#", 1)[0].strip()
                if token:
                    check_line(kind, token, name, excluded)
        except FileNotFoundError:
            # The legacy optional lists are created on the first engine start.
            if not name.endswith("-user.txt"):
                unavailable.append(name)
        except (OSError, ValueError):
            unavailable.append(name)

    for kind, excluded, token in inline_lists(scope):
        if keys[kind]:
            check_line(kind, token, INLINE_SOURCE, excluded)

    try:
        # The current editable scope is already checked by the dialog itself.
        if scope is not None:
            common = load(directory)
            for kind, token in common:
                if keys[kind]:
                    check_line(kind, token, "Общий список Kitsune", False)
        else:
            for name, rules in load_profiles(directory).items():
                if name in STRATEGY_COMMANDS:
                    for kind, token in rules:
                        if keys[kind]:
                            check_line(kind, token, name + " (Мои адреса)", False)
    except (OSError, ValueError):
        unavailable.append("Мои адреса")
    return {entry: found for entry, found in hits.items() if found}, unavailable


def attach_command(command, engine_dir, directory, entries):
    """Use additional positive list arguments wherever the original strategy has
    the corresponding general hostlist or IP set; leave exclusions and ports intact."""
    directory = Path(directory)
    entries = parse(serialize(entries))
    result = command
    targets = (
        ("domain", "hostlist", "list-general-user.txt", DOMAINS_NAME),
        ("ip", "ipset", "ipset-all.txt", IPS_NAME),
    )
    for kind, option, base, filename in targets:
        values = [value for rule_kind, value in entries if rule_kind == kind]
        if not values:
            continue
        original = f'--{option}="{Path(engine_dir) / "lists" / base}"'
        if original not in result:
            raise ValueError(f"Стратегия не подключает пользовательский список: {kind}.")
        target = directory / filename
        if '"' in str(target) or any(c in str(target) for c in "\r\n"):
            raise ValueError("Некорректный каталог пользовательских списков.")
        directory.mkdir(parents=True, exist_ok=True)
        atomic_write(target, ("\n".join(values) + "\n").encode("ascii"))
        result = result.replace(original, original + f' --{option}="{target}"')
    if len(result) >= 32767:
        raise ValueError("Команда запуска слишком длинная.")
    return result
