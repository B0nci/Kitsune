"""Windows CI: validate bundled engine command lines without starting packet capture."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import engine_core
import user_lists
from kitsune_launcher import build_engine_command
from strategy_catalog import STRATEGY_COMMANDS


def run_engine(command, engine, label, **extra):
    retries = 0
    for attempt in range(3):
        result = subprocess.run(command, cwd=engine / 'bin', capture_output=True, timeout=20, **extra)
        if (result.returncode & 0xFFFFFFFF) != 0xC0000142 or result.stdout or result.stderr or attempt == 2:
            return result, retries
        retries += 1
        print(f'DLL initialization retry: {label}', flush=True)
        time.sleep(1.0)
    raise AssertionError('unreachable')


def main():
    with tempfile.TemporaryDirectory(prefix='Kitsune проверка движка ') as directory:
        engine = Path(directory) / 'engine'
        shutil.copytree(ROOT / 'engine', engine)
        engine_core.check_engine(engine)
        version, version_retries = run_engine([str(engine / "bin" / "winws2.exe"), "--version"], engine, "--version")
        if version.returncode:
            raise RuntimeError(f"Engine version failed: {version.returncode}")
        print((version.stdout + version.stderr).decode("utf-8", errors="replace").strip(), flush=True)
        user_directory = Path(directory) / 'user lists'
        user_lists.save_scope(user_directory, None,
                              user_lists.parse('example.com\n192.0.2.1\n2001:db8::/32'))
        first = next(iter(STRATEGY_COMMANDS))
        user_lists.save_scope(user_directory, first,
                              user_lists.parse('only-first.example\n198.51.100.0/24'))
        count, retries = 0, version_retries
        for ws in engine_core.WS_MODES:
            engine_core.save_config(engine, 'disabled', '1024-65535', '1024-65535', ws)
            values = engine_core.prepare_config(engine)
            for name in STRATEGY_COMMANDS:
                command = build_engine_command(name, engine, values)
                command = user_lists.attach_command(command, engine, Path(directory) / 'user lists',
                    user_lists.parse('example.com\n192.0.2.1\n2001:db8::/32\n'))
                executable, separator, arguments = command.partition('" ')
                if not separator or not executable.startswith('"'):
                    raise RuntimeError('Unexpected executable command format')
                verified = executable + separator + '--dry-run ' + arguments
                result, attempts = run_engine(verified, engine, f'{name} / {ws}', executable=str(engine / 'bin' / 'winws2.exe'))
                retries += attempts
                time.sleep(0.15)
                if result.returncode:
                    tail = (result.stdout + result.stderr).decode('utf-8', errors='replace')[-2500:]
                    raise RuntimeError(f'{name} / {ws}: exit {result.returncode}\n{tail}')
                count += 1
        print(f'PASS: {count} command dry-runs with user lists; {retries} DLL-init retries; packet capture not started')


if __name__ == '__main__':
    main()
