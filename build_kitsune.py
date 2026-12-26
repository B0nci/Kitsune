"""Build the Windows installer for Kitsune (run on Windows x64)."""
from __future__ import annotations

import importlib.metadata
import hashlib
import json
from app_version import VERSION, FILE_VERSION
from engine_updates import INTEGRITY_FILE, write_engine_integrity
import os
from pathlib import Path
import platform
import shutil
import struct
import subprocess
import sys
import traceback

ROOT = Path(__file__).resolve().parent
BUILD = ROOT / ".build"
RELEASE = ROOT / "release"
LOG = ROOT / "build.log"
APP = RELEASE / "Kitsune"
EXTERNAL = "--external-engine" in sys.argv or not (ROOT / "engine/bin/winws2.exe").is_file()
SETUP = RELEASE / (f"Kitsune_Setup_v{VERSION}_ExternalEngine.exe" if EXTERNAL else f"Kitsune_Setup_v{VERSION}.exe")
CACHE = BUILD / "setup-cache.json"
OFFLINE = "--offline" in sys.argv
FORCE = "--force" in sys.argv
DEPS = {
    "customtkinter": "customtkinter>=5.2,<6",
    "Pillow": "Pillow>=10,<14",
    "psutil": "psutil>=5.9,<8",
    "pywin32": "pywin32",
    "pystray": "pystray>=0.19,<1",
}


def log(message):
    message = str(message)
    print(message, flush=True)
    with LOG.open("a", encoding="utf-8") as stream:
        stream.write(message + "\n")


def run(*args):
    args = [str(arg) for arg in args]
    log("> " + subprocess.list2cmdline(args))
    # Preserve console visibility, including compilation failures.
    with subprocess.Popen(args, cwd=ROOT, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, text=True,
                          encoding="utf-8", errors="replace",
                          env={**os.environ, "PYTHONUTF8": "1",
                               "PYTHONIOENCODING": "utf-8"}) as proc:
        for line in proc.stdout:
            log(line.rstrip("\r\n"))
        result = proc.wait()
    if result:
        raise RuntimeError(f"Command failed with exit code {result}: {args[0]}")


def build_requirements():
    """Prefer runtime package versions that the existing launcher used."""
    result = ["PyInstaller>=6.11,<7"]
    for name, fallback in DEPS.items():
        try:
            version = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            result.append(fallback)
        else:
            result.append(f"{name}=={version}")
    return result


def locate_inno():
    supplied = os.environ.get("KITSUNE_ISCC")
    if supplied:
        path = Path(supplied.strip('"'))
        if path.is_file():
            return path
        raise RuntimeError("KITSUNE_ISCC does not point to ISCC.exe")
    discovered = shutil.which("ISCC.exe")
    if discovered:
        return Path(discovered)
    folders = [os.environ.get("ProgramFiles(x86)"),
               os.environ.get("ProgramFiles"),
               os.environ.get("LOCALAPPDATA")]
    for folder in filter(None, folders):
        for relative in ("Inno Setup 7", "Inno Setup 6",
                         "Programs/Inno Setup 7", "Programs/Inno Setup 6"):
            path = Path(folder) / relative / "ISCC.exe"
            if path.is_file():
                return path
    return None


def ensure_inno():
    path = locate_inno()
    if path:
        return path
    if OFFLINE:
        raise RuntimeError("Offline build requires an existing Inno Setup installation.")
    log("Inno Setup 6.3+ was not found.")
    log("Official installer: https://jrsoftware.org/isdl.php")
    if shutil.which("winget.exe"):
        response = input("Install Inno Setup via Windows Package Manager? [y/N]: ")
        if response.strip().lower() in {"y", "yes", "д", "да"}:
            run("winget.exe", "install", "-e", "--id", "JRSoftware.InnoSetup",
                "--source", "winget")
            path = locate_inno()
            if path:
                return path
    raise RuntimeError("Install Inno Setup 6.3 or newer and rerun Build_Kitsune.cmd.")


def pe_machine(path):
    """Validate the PE headers; return IMAGE_FILE_HEADER.Machine."""
    with path.open("rb") as stream:
        if stream.read(2) != b"MZ":
            raise RuntimeError(f"Not a Windows executable: {path}")
        stream.seek(0x3C)
        position, = struct.unpack("<I", stream.read(4))
        stream.seek(position)
        if stream.read(4) != b"PE\0\0":
            raise RuntimeError(f"Bad PE signature: {path}")
        return struct.unpack("<H", stream.read(2))[0]


def digest(path):
    hash_ = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            hash_.update(chunk)
    return hash_.hexdigest()


def source_fingerprint():
    files = [ROOT / name for name in (
        "app_version.py", "engine_core.py", "kitsune_launcher.py", "kitsune_app.py", "runtime_features.py", "user_lists.py", "engine_updates.py", "game_diagnostics.py", "collect_runtime_notices.py",
        "strategy_catalog.py", "build_kitsune.py", "Kitsune_Setup.iss", "Kitsune.ico",
        "LICENSE", "FLOWSEAL_NOTICE.txt", "THIRD_PARTY_NOTICES.md", "native/WINDIVERT_LICENSE_REFERENCE.txt",
        "native/UPSTREAM_LICENSE.txt", "native/LUAJIT_COPYRIGHT.txt",
    )]
    if not EXTERNAL:
        files.extend(p for p in (ROOT / "engine").rglob("*") if p.is_file())
        files.extend(p for p in (ROOT / "native" / "cygwin").rglob("*") if p.is_file())
    manifest = [(str(p.relative_to(ROOT)), digest(p)) for p in sorted(files)]
    return hashlib.sha256(json.dumps({"external": EXTERNAL, "files": manifest}).encode("utf-8")).hexdigest()


def setup_is_current(fingerprint):
    if FORCE or not SETUP.is_file():
        return False
    try:
        entry = json.loads(CACHE.read_text("utf-8"))
        return entry == {"source": fingerprint, "setup": digest(SETUP)} and pe_machine(SETUP) in (0x14c, 0x8664)
    except (OSError, ValueError, RuntimeError, struct.error):
        return False


def runtime_ready(python):
    if not python.is_file():
        return False
    try:
        run(python, "-c", "import customtkinter, PIL, psutil, pystray, win32api, win32job, win32process, PyInstaller")
        run(python, "-m", "pip", "check")
        return True
    except (OSError, RuntimeError):
        return False


def generate_version_resource():
    version = ".".join(str(x) for x in FILE_VERSION)
    target = BUILD / "version_info.txt"
    pairs = [
        ("CompanyName", "Kitsune"), ("FileDescription", "Kitsune Launcher"),
        ("FileVersion", version), ("InternalName", "Kitsune"),
        ("OriginalFilename", "Kitsune.exe"), ("ProductName", "Kitsune"),
        ("ProductVersion", version),
    ]
    strings = ", ".join(f"StringStruct({k!r}, {v!r})" for k,v in pairs)
    target.write_text(
        f"VSVersionInfo(ffi=FixedFileInfo(filevers={FILE_VERSION!r}, prodvers={FILE_VERSION!r}, "
        "mask=0x3f, flags=0x0, OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)), "
        f"kids=[StringFileInfo([StringTable('040904B0', [{strings}])]), "
        "VarFileInfo([VarStruct('Translation', [1033, 1200])])])", encoding="utf-8")
    return target


def open_result():
    (RELEASE / (SETUP.name + ".sha256")).write_text(f"{digest(SETUP)}  {SETUP.name}\n", encoding="ascii")
    log(f"SUCCESS: {SETUP}")
    log("Distribute only the Setup EXE. Do not move the installed Kitsune.exe alone.")
    if "--no-open" in sys.argv:
        return
    try:
        os.startfile(str(SETUP if "--install" in sys.argv else RELEASE))
    except OSError as error:
        log(f"Open failed: {error}. Run the setup EXE from release manually.")


def main():
    LOG.write_text("", encoding="utf-8")
    if os.name != "nt" or struct.calcsize("P") != 8 or platform.machine().lower() not in {"amd64", "x86_64"}:
        raise RuntimeError("Run the builder with 64-bit Python on Windows x64.")
    if sys.version_info < (3, 10) or sys.version_info >= (3, 15):
        raise RuntimeError("Use Python 3.10-3.14 x64 (3.11 or 3.12 recommended).")
    for name in ("kitsune_launcher.py", "kitsune_app.py", "runtime_features.py", "user_lists.py", "engine_updates.py", "game_diagnostics.py", "collect_runtime_notices.py", "strategy_catalog.py", "engine_core.py", "app_version.py", "Kitsune.ico", "Kitsune_Setup.iss", "LICENSE", "FLOWSEAL_NOTICE.txt", "THIRD_PARTY_NOTICES.md"):
        if not (ROOT / name).is_file():
            raise RuntimeError(f"Missing build input: {name}")
    if not EXTERNAL:
        import engine_core
        engine_core.check_engine(ROOT / "engine")
    log("Installer mode: " + ("external engine (not bundled)" if EXTERNAL else "bundled engine"))
    fingerprint = source_fingerprint()
    if setup_is_current(fingerprint):
        log("Using verified, unchanged installer from the previous build.")
        open_result()
        return
    # Detect a missing installer compiler before doing the longer Python build.
    iscc = ensure_inno()
    BUILD.mkdir(exist_ok=True)
    RELEASE.mkdir(exist_ok=True)
    venv = BUILD / "venv"
    python = venv / "Scripts" / "python.exe"
    if not python.is_file():
        run(sys.executable, "-m", "venv", venv)
    if not runtime_ready(python):
        requirements = build_requirements()
        if OFFLINE:
            wheels = ROOT / "wheels"
            if not wheels.is_dir():
                raise RuntimeError("Offline build needs an initialized venv or a local wheels folder.")
            run(python, "-m", "pip", "install", "--no-index", "--find-links", wheels, *requirements)
        else:
            run(python, "-m", "pip", "install", *requirements)
        if not runtime_ready(python):
            raise RuntimeError("Build environment failed dependency validation")
    else:
        log("Reusing validated build environment; skipping Internet dependency installation.")
    version_resource = generate_version_resource()
    run(python, "-m", "py_compile", ROOT / "kitsune_launcher.py", ROOT / "strategy_catalog.py",
        ROOT / "engine_core.py", ROOT / "app_version.py", ROOT / "kitsune_app.py", ROOT / "runtime_features.py", ROOT / "user_lists.py", ROOT / "engine_updates.py", ROOT / "game_diagnostics.py", ROOT / "collect_runtime_notices.py")

    # Keep the elevated entrypoint and all runtime DLLs in protected Program Files.
    # Do not use --onefile for this UAC-elevated program.
    if SETUP.exists():
        SETUP.unlink()
    run(python, "-m", "PyInstaller", "--noconfirm", "--clean",
        "--onedir", "--windowed", "--uac-admin", "--noupx",
        "--name", "Kitsune", "--icon", ROOT / "Kitsune.ico",
        "--version-file", version_resource,
        "--collect-all", "customtkinter",
        "--hidden-import", "PIL._tkinter_finder",
        "--hidden-import", "pystray._win32",
        "--hidden-import", "win32timezone",
        "--distpath", RELEASE, "--workpath", BUILD / "pyinstaller",
        "--specpath", BUILD, ROOT / "kitsune_app.py")
    if pe_machine(APP / "Kitsune.exe") != 0x8664:
        raise RuntimeError("Expected an x64 Kitsune.exe.")
    if not (APP / "_internal").is_dir():
        raise RuntimeError("Runtime directory is missing.")
    shutil.copy2(ROOT / "Kitsune.ico", APP / "Kitsune.ico")
    for notice in ("LICENSE", "FLOWSEAL_NOTICE.txt", "THIRD_PARTY_NOTICES.md"):
        shutil.copy2(ROOT / notice, APP / notice)
    shutil.copy2(ROOT / "native/UPSTREAM_LICENSE.txt", APP / "WINWS2_UPSTREAM_LICENSE.txt")
    shutil.copy2(ROOT / "native/LUAJIT_COPYRIGHT.txt", APP / "LUAJIT_COPYRIGHT.txt")
    if not EXTERNAL:
        bundled = APP / "engine"
        bundled.mkdir(exist_ok=True)
        write_engine_integrity(ROOT / "engine", bundled / INTEGRITY_FILE)
        shutil.copy2(ROOT / "native/WINDIVERT_LICENSE_REFERENCE.txt", APP / "WINDIVERT_LICENSE_REFERENCE.txt")
        shutil.copytree(ROOT / "native" / "cygwin", APP / "Cygwin-licenses", dirs_exist_ok=True)
    run(python, ROOT / "collect_runtime_notices.py", APP / "runtime-notices")
    # Pre-create a Unicode INI so the installer can write any Unicode path.
    (APP / "Kitsune.ini").write_text("[Kitsune]\r\n", encoding="utf-16", newline="")
    flags = ["/DExternalEngineOnly=1"] if EXTERNAL else []
    run(iscc, f"/DMyAppVersion={VERSION}", f"/DMyAppFileVersion={'.'.join(map(str, FILE_VERSION))}",
        *flags, ROOT / "Kitsune_Setup.iss")
    pe_machine(SETUP)
    CACHE.write_text(json.dumps({"source": fingerprint, "setup": digest(SETUP)}), encoding="utf-8")
    open_result()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        log(traceback.format_exc())
        sys.exit(1)
