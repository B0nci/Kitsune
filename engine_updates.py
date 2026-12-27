"""Local, hash-verified updates of the owned engine only; no downloads or execution."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import tempfile
import zipfile
import uuid

import engine_core

MAX_ARCHIVE = 128 * 1024 * 1024
MAX_EXPANDED = 256 * 1024 * 1024
MAX_FILES = 2000
TOP_DIRS = {'bin', 'lua', 'lists', 'utils'}
RESERVED = {'CON', 'PRN', 'AUX', 'NUL', *(f'COM{i}' for i in range(1, 10)), *(f'LPT{i}' for i in range(1, 10))}
PRESERVE = tuple(f'lists/{name}' for name in engine_core.USER_LISTS) + (
    'utils/game_filter.enabled', 'utils/youtube_ws.enabled',
)


def is_link(path):
    info = path.lstat()
    return path.is_symlink() or bool(getattr(info, 'st_file_attributes', 0) & 0x400)


def roots(app_dir):
    parent = Path(app_dir).resolve(strict=True)
    current, previous = parent / 'engine', parent / '.kitsune-engine-previous'
    for path in (current, previous):
        if os.path.lexists(path) and (is_link(path) or not path.is_dir()):
            raise ValueError(f'Недопустимый путь движка: {path.name}')
    return parent, current, previous


def recover_interrupted_update(app_dir):
    """Repair only unambiguous directory-renaming interruptions; never delete data."""
    parent, current, previous = roots(app_dir)
    swap = parent / '.kitsune-engine-swap'
    if os.path.lexists(swap) and (is_link(swap) or not swap.is_dir()):
        raise ValueError('Недопустимый путь незавершённого отката')
    if swap.exists():
        if current.exists() and previous.exists():
            raise ValueError('Неоднозначное состояние обновления; требуется ручная проверка')
        check_recovery_engine(swap)
        if not current.exists():
            # Current was moved aside, but rollback did not install previous yet.
            swap.rename(current)
            return 'Восстановлен движок после прерванного отката.'
        check_recovery_engine(current)
        swap.rename(previous)
        return 'Завершено сохранение резервной версии после прерванного отката.'
    if not current.exists() and previous.exists():
        check_recovery_engine(previous)
        previous.rename(current)
        return 'Восстановлен движок после прерванного обновления.'
    return ''


def entry_path(info):
    # ZipInfo normalizes backslashes on Windows; inspect the original central-directory name.
    name = info.orig_filename
    if '\\' in name or name.startswith('/') or ':' in name or '\x00' in name:
        raise ValueError('Недопустимый путь внутри архива')
    parts = PurePosixPath(name).parts
    if parts and parts[0] == 'engine':
        parts = parts[1:]
    if not parts and info.is_dir():
        return None
    if not parts or parts[0] not in TOP_DIRS or len(parts) < 2 and not info.is_dir():
        raise ValueError('Архив содержит неизвестные файлы или структуру')
    for part in parts:
        if (part in ('.', '..') or not re.fullmatch(r'[A-Za-z0-9_.-]+', part)
                or part.endswith('.') or part.split('.')[0].upper() in RESERVED):
            raise ValueError('Недопустимое имя файла в архиве')
    mode = (info.external_attr >> 16) & 0o170000
    if mode not in (0, stat.S_IFDIR, stat.S_IFREG):
        raise ValueError('Ссылки и специальные файлы не разрешены')
    return Path(*parts)


def extract_checked(archive, target):
    seen = set()
    with zipfile.ZipFile(archive) as source:
        members = source.infolist()
        if len(members) > MAX_FILES or sum(info.file_size for info in members) > MAX_EXPANDED:
            raise ValueError('Архив движка слишком велик')
        for info in members:
            rel = entry_path(info)
            if rel is None:
                continue
            key = rel.as_posix().casefold()
            if key in seen:
                raise ValueError('Дублирующиеся пути в архиве')
            seen.add(key)
            path = target / rel
            if info.is_dir():
                path.mkdir(parents=True, exist_ok=True)
            else:
                path.parent.mkdir(parents=True, exist_ok=True)
                with source.open(info) as inp, path.open('xb') as out:
                    shutil.copyfileobj(inp, out, length=1024 * 1024)


def check_candidate(root):
    engine_core.check_engine(root)
    # Header sanity check, not publisher authentication: this installer is x64 only.
    for name in ('winws2.exe', 'WinDivert.dll', 'WinDivert64.sys', 'cygwin1.dll'):
        path = root / 'bin' / name
        with path.open('rb') as stream:
            header = stream.read(64)
            if len(header) != 64 or header[:2] != b'MZ':
                raise ValueError(f'Некорректный PE-файл: {name}')
            offset = int.from_bytes(header[60:64], 'little')
            if offset < 64 or offset > path.stat().st_size - 6:
                raise ValueError(f'Некорректный PE-заголовок: {name}')
            stream.seek(offset)
            signature = stream.read(6)
            if signature[:4] != b'PE\x00\x00' or signature[4:] != b'\x64\x86':
                raise ValueError(f'Ожидается Windows x64: {name}')


INTEGRITY_FILE = ".kitsune-integrity.json"


def engine_hashes(root):
    paths = [name for name in engine_core.REQUIRED if not name.startswith("lists/")]
    paths.extend(f"bin/{name}" for name in engine_core.blob_names(root / "lua" / "blobs.lua"))
    hashes = {}
    for name in paths:
        path = root / name
        if is_link(path) or is_link(path.parent):
            raise ValueError(f"Недопустимая ссылка в движке: {name}")
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        hashes[name] = digest.hexdigest()
    return hashes


def write_engine_integrity(root, destination=None):
    hashes = engine_hashes(root)
    engine_core.atomic_write(destination or root / INTEGRITY_FILE,
                             json.dumps(hashes, sort_keys=True).encode("ascii"))


def verify_engine_integrity(root):
    manifest = root / INTEGRITY_FILE
    if not os.path.lexists(manifest):
        return False
    if is_link(manifest) or manifest.stat().st_size > 256_000:
        raise ValueError("Недопустимый файл контрольных сумм движка.")
    expected = json.loads(manifest.read_text(encoding="ascii"))
    actual = engine_hashes(root)
    if not isinstance(expected, dict) or set(expected) != set(actual):
        raise ValueError("Список файлов движка отличается от контрольного.")
    mismatches = [name for name, digest in actual.items() if expected[name] != digest]
    if mismatches:
        raise ValueError("Контрольные суммы движка не совпадают: " + ", ".join(mismatches))
    return True


def check_recovery_engine(root):
    engine_core.check_engine(root)
    verify_engine_integrity(root)


def stage_archive(archive, sha256, stage):
    if not re.fullmatch(r'[0-9a-fA-F]{64}', sha256):
        raise ValueError('Укажите SHA-256 из доверенного источника')
    protected_copy = stage / 'download.zip'
    digest = hashlib.sha256()
    size = 0
    with Path(archive).open('rb') as inp, protected_copy.open('xb') as out:
        for chunk in iter(lambda: inp.read(1024 * 1024), b''):
            size += len(chunk)
            if size > MAX_ARCHIVE:
                raise ValueError('Архив движка слишком велик')
            digest.update(chunk)
            out.write(chunk)
    if digest.hexdigest() != sha256.lower():
        raise ValueError('SHA-256 архива не совпадает')
    candidate = stage / 'candidate'
    candidate.mkdir()
    extract_checked(protected_copy, candidate)
    check_candidate(candidate)
    return candidate


def preserve_settings(current, candidate):
    for relative in PRESERVE:
        source = current / relative
        if os.path.lexists(source):
            if is_link(source) or is_link(source.parent) or not source.is_file() or source.stat().st_size > 4_000_000:
                raise ValueError('Недопустимый файл пользовательских настроек')
            dest = candidate / relative
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, dest)


def install_update(app_dir, archive, sha256):
    """Keep the old directory intact until the staged engine has passed preflight."""
    parent, current, previous = roots(app_dir)
    if not current.is_dir():
        raise ValueError('Встроенный движок отсутствует')
    if os.path.lexists(parent / '.kitsune-engine-swap'):
        raise ValueError('Сначала восстановите незавершённый откат')
    with tempfile.TemporaryDirectory(prefix='.kitsune-update-', dir=parent) as work:
        candidate = stage_archive(archive, sha256, Path(work))
        preserve_settings(current, candidate)
        check_candidate(candidate)
        write_engine_integrity(candidate)
        verify_engine_integrity(candidate)
        # A previous installation can contain user files. Never recursively
        # delete it or move it into the temporary staging directory.
        archived = None
        if previous.exists():
            archived = parent / ('.kitsune-engine-archive-' + uuid.uuid4().hex)
            previous.rename(archived)
        try:
            current.rename(previous)
            try:
                candidate.rename(current)
            except OSError:
                previous.rename(current)
                raise
        except OSError:
            if archived and not previous.exists() and current.exists():
                archived.rename(previous)
            raise
        if archived:
            return f'Движок обновлён. Старая копия сохранена в {archived.name}.'


def rollback(app_dir):
    parent, current, previous = roots(app_dir)
    if not previous.is_dir():
        raise ValueError('Резервная версия движка не найдена')
    check_recovery_engine(previous)
    # Fail closed if an earlier interrupted swap needs manual recovery.
    swap = parent / '.kitsune-engine-swap'
    if os.path.lexists(swap):
        raise ValueError('Обнаружен незавершённый откат; требуется ручная проверка')
    if not current.exists():
        previous.rename(current)
        return
    current.rename(swap)
    try:
        previous.rename(current)
        try:
            swap.rename(previous)
        except OSError:
            current.rename(previous)
            raise
    except OSError:
        swap.rename(current)
        raise


def archive_identity(app_dir, selected):
    """Only direct, non-linked archives created by install_update are eligible."""
    parent, _, _ = roots(app_dir)
    path = Path(selected)
    # Windows may supply an 8.3 alias for the installation directory.
    # Resolve only the parent, so a link in place of the archive stays visible.
    if (not re.fullmatch(r'\.kitsune-engine-archive-[0-9a-f]{32}', path.name)
            or path.parent.resolve(strict=True) != parent or is_link(path) or not path.is_dir()):
        raise ValueError('Выберите папку .kitsune-engine-archive-… в каталоге Kitsune.')
    return path.stat()


def recycle_archive(app_dir, selected, confirmed, started_engine):
    """Revalidate both recovery paths and the confirmed directory before removal."""
    parent, current, previous = roots(app_dir)
    if os.path.lexists(parent / '.kitsune-engine-swap'):
        raise ValueError('Сначала завершите откат движка.')
    if started_engine is None or not os.path.samestat(started_engine, current.stat()):
        raise ValueError('Перед очисткой запустите и остановите текущий встроенный движок.')
    for root in (current, previous):
        check_candidate(root)
        if not verify_engine_integrity(root):
            raise ValueError('Для очистки нужны контрольные суммы текущей и резервной версий.')
    if not os.path.samestat(confirmed, archive_identity(parent, selected)):
        raise ValueError('Папка архива изменилась. Выберите её заново.')
    archive = parent / Path(selected).name
    # Reject junctions and symlinks before descending into any directory.
    pending = [archive]
    while pending:
        for entry in pending.pop().iterdir():
            if is_link(entry):
                raise ValueError('Архив содержит ссылки. Очистка отменена.')
            if entry.is_dir():
                pending.append(entry)
    check_candidate(archive)
    if not os.path.samestat(confirmed, archive_identity(parent, archive)):
        raise ValueError('Папка архива изменилась. Выберите её заново.')
    return _recycle_folder(archive)


def _recycle_folder(path):
    import pythoncom
    from win32com.shell import shell, shellcon

    pythoncom.CoInitialize()
    try:
        # Keep Windows confirmation if the volume cannot use the Recycle Bin.
        flags = (shellcon.FOF_ALLOWUNDO | shellcon.FOF_WANTNUKEWARNING
                 | shellcon.FOF_NORECURSEREPARSE | shellcon.FOF_NO_CONNECTED_ELEMENTS)
        status, cancelled = shell.SHFileOperation((0, shellcon.FO_DELETE, str(path), None, flags))
    finally:
        pythoncom.CoUninitialize()
    if cancelled:
        return 'Очистка отменена в Windows. Проверьте содержимое архива.'
    if status or os.path.lexists(path):
        raise OSError(f'Windows не завершила очистку архива (код {status}).')
    return 'Старый архив удалён. Версия для отката сохранена.'
