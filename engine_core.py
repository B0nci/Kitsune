"""Local configuration and preflight for the provided Zapret 2.0.0 engine.
No scripts, network access, service installation or Windows global settings.
"""
from pathlib import Path
import os
import re
import tempfile

REQUIRED = (
    "bin/winws2.exe", "bin/WinDivert.dll", "bin/WinDivert64.sys", "bin/cygwin1.dll",
    "lua/blobs.lua", "lua/zapret-lib.lua", "lua/zapret-antidpi.lua",
    "lua/wssize-compensate.lua", "lua/wssize-retry.lua",
    "lists/list-general.txt", "lists/list-google.txt", "lists/list-exclude.txt",
    "lists/ipset-all.txt", "lists/ipset-exclude.txt",
)
GAME_MODES = ("disabled", "all", "tcp", "udp")
WS_MODES = ("disabled", "ws-fake", "ws-disorder", "ws-disorder2")
DEFAULT_RANGE = "1024-65535"
USER_LISTS = {
    "ipset-exclude-user.txt": b"203.0.113.113/32\r\n",
    "list-general-user.txt": b"# Never leave this file empty\r\ndomain.example.abc\r\n",
    "list-exclude-user.txt": b"domain.example.abc\r\n",
}
# The original, unmodified mode arguments are supplied below by extraction.

def blob_names(lua_file):
    text = lua_file.read_text(encoding="utf-8-sig")
    match = re.search(r"(?m)^\s*local\s+blobs\s*=\s*\{\s*\n(.*?)^\s*\}", text, re.S | re.M)
    if not match:
        raise ValueError("Неизвестный формат таблицы blobs.lua")
    result = []
    for line in match.group(1).splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("--"):
            continue
        row = re.fullmatch(r'\s*[A-Za-z_]\w*\s*=\s*"([A-Za-z0-9_.-]+\.bin)"\s*,?\s*(?:--.*)?', line)
        if not row:
            raise ValueError("Неизвестная запись в таблице blobs.lua")
        result.append(row.group(1))
    if not result:
        raise ValueError("Таблица blobs.lua пуста")
    return tuple(dict.fromkeys(result))


def check_engine(root):
    root = Path(root)
    failures = []
    for relative in REQUIRED:
        try:
            with (root / relative).open("rb") as f:
                if not f.read(1) and not relative.startswith("lists/"):
                    failures.append(f"{relative} (пустой)")
        except OSError:
            failures.append(f"{relative} (нет доступа или файла)")
    if not (root / "utils").is_dir():
        failures.append("utils/ (нет папки)")
    try:
        blobs = blob_names(root / "lua" / "blobs.lua")
    except (OSError, ValueError, UnicodeError) as error:
        failures.append(f"blobs.lua: {error}")
        blobs = ()
    for name in blobs:
        try:
            with (root / "bin" / name).open("rb") as f:
                if not f.read(1):
                    failures.append(f"bin/{name} (пустой)")
        except OSError:
            failures.append(f"bin/{name} (нет доступа или файла)")
    if failures:
        raise OSError("Проверка движка не пройдена: " + "; ".join(failures))
    return len(blobs)


def read_config(path):
    try:
        raw = path.read_bytes()
    except FileNotFoundError:
        return None
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("cp1251")


def normalize_range(value):
    value = value.replace(" ", "")
    if not value:
        raise ValueError("Пустой диапазон портов")
    for item in value.split(","):
        if not re.fullmatch(r"[1-9][0-9]{0,4}(?:-[1-9][0-9]{0,4})?", item):
            raise ValueError("Некорректный диапазон портов")
        parts = [int(x) for x in item.split("-")]
        if not 1 <= parts[0] <= parts[-1] <= 65535:
            raise ValueError("Порты должны быть в диапазоне 1–65535")
    return value


def load_config(root):
    root = Path(root)
    game = read_config(root / "utils" / "game_filter.enabled")
    mode, tcp, udp = "disabled", DEFAULT_RANGE, DEFAULT_RANGE
    for line in (game or "").splitlines():
        if line.startswith(";"):
            continue
        key, sep, value = line.partition("=")
        key = key.casefold()
        if key == "mode":
            mode = value.casefold()
        elif key == "all":
            mode = "all"
        elif key in ("tcp", "udp"):
            if not sep or not value:
                mode = key
            else:
                try:
                    valid = normalize_range(value)
                except ValueError:
                    valid = DEFAULT_RANGE
                if key == "tcp":
                    tcp = valid
                else:
                    udp = valid
    if mode not in GAME_MODES:
        mode = "disabled"
    ws = read_config(root / "utils" / "youtube_ws.enabled")
    ws_mode = "ws-disorder" if ws is None else "disabled"
    for line in (ws or "").splitlines():
        match = re.fullmatch(r"mode=([a-z][a-z0-9-]*)", line, re.I)
        if match:
            ws_mode = match.group(1).casefold()
    if ws_mode not in WS_MODES:
        ws_mode = "disabled"
    return {"game_mode": mode, "tcp": tcp, "udp": udp, "ws_mode": ws_mode}


def atomic_write(path, data):
    path = Path(path)
    fd, temp = tempfile.mkstemp(prefix=".kitsune-config-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


def save_config(root, game_mode, tcp, udp, ws_mode):
    if game_mode not in GAME_MODES or ws_mode not in WS_MODES:
        raise ValueError("Неизвестный режим")
    tcp, udp = normalize_range(tcp), normalize_range(udp)
    utils = Path(root) / "utils"
    game = utils / "game_filter.enabled"
    ws = utils / "youtube_ws.enabled"
    previous = game.read_bytes() if game.exists() else None
    atomic_write(game, f"mode={game_mode}\r\ntcp={tcp}\r\nudp={udp}\r\n".encode("ascii"))
    try:
        atomic_write(ws, f"mode={ws_mode}\r\n".encode("ascii"))
    except OSError:
        if previous is None:
            game.unlink(missing_ok=True)
        else:
            atomic_write(game, previous)
        raise


def create_if_missing(path, data):
    try:
        with path.open("xb") as file:
            file.write(data)
    except FileExistsError:
        pass


def prepare_config(root):
    root = Path(root)
    config = load_config(root)
    for name, data in USER_LISTS.items():
        create_if_missing(root / "lists" / name, data)
    create_if_missing(root / "utils" / "youtube_ws.enabled",
                      f"mode={config['ws_mode']}\r\n".encode("ascii"))
    mode = config["game_mode"]
    ws = config["ws_mode"]
    options, profile = WS_COMMANDS[ws]
    if profile:
        lua = (root / "lua").resolve()
        options = (f' --wf-tcp-empty=1 --ipcache-hostname=1'
                   f' --lua-init=@"{lua / "wssize-compensate.lua"}"'
                   f' --lua-init=@"{lua / "wssize-retry.lua"}"' + options)
    return {
        "gamefiltertcp": config["tcp"] if mode in ("all", "tcp") else "12",
        "gamefilterudp": config["udp"] if mode in ("all", "udp") else "12",
        "youtubewsoptions": options,
        "youtubewsprofile": profile,
    }

WS_COMMANDS = {'disabled': ('', ''), 'ws-fake': (' --blob=gz:0x00000000', '--name=GooglevideoWS --filter-tcp=443 --hostlist-domains=googlevideo.com --payload=all --in-range=-s1 --lua-desync=wssize_first_retry --lua-desync=wssize_compensate --in-range=x --lua-desync=wssize:wsize=1:scale=1 --payload=tls_client_hello --lua-desync=fake:blob=gz:tcp_seq=-10000:tcp_ack=-66000:ip_id=zero:repeats=5 --lua-desync=multidisorder:pos=1,midsld:ip_id=zero --new'), 'ws-disorder': ('', '--name=GooglevideoWS --filter-tcp=443 --hostlist-domains=googlevideo.com --payload=all --in-range=-s1 --lua-desync=wssize_first_retry --lua-desync=wssize_compensate --in-range=x --lua-desync=wssize:wsize=1:scale=1 --payload=tls_client_hello --lua-desync=multidisorder:pos=1,midsld-1:ip_id=zero --new'), 'ws-disorder2': ('', '--name=GooglevideoWS --filter-tcp=443 --hostlist-domains=googlevideo.com --payload=all --in-range=-s1 --lua-desync=wssize_first_retry --lua-desync=wssize_compensate --in-range=x --lua-desync=wssize:wsize=1:scale=1 --payload=tls_client_hello --lua-desync=multidisorder:pos=1,sld+2,midsld+2,endhost-3:ip_id=zero --new')}
