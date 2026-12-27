"""Click the three main navigation buttons in the installed Windows launcher."""
import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
from statistics import median
import subprocess
import sys
import tempfile
import time

import psutil
import win32api
import win32con
import win32gui
import win32process

USER32 = ctypes.windll.user32
USER32.GetDpiForWindow.argtypes = [wintypes.HWND]
USER32.GetDpiForWindow.restype = wintypes.UINT


def wait_for(find, description, interval=0.1):
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        result = find()
        if result:
            return result
        time.sleep(interval)
    raise AssertionError(f"Timed out: {description}")


def find_window(pid, title):
    matches = []

    def collect(hwnd, _):
        if (win32process.GetWindowThreadProcessId(hwnd)[1] == pid
                and win32gui.IsWindowVisible(hwnd)
                and win32gui.GetWindowText(hwnd) == title):
            matches.append(hwnd)
        return True

    win32gui.EnumWindows(collect, None)
    return matches[0] if matches else None


def click_button(hwnd, x):
    scale = USER32.GetDpiForWindow(hwnd) / 96
    point = win32gui.ClientToScreen(hwnd, (round(x * scale), round(574 * scale)))
    win32gui.SetForegroundWindow(hwnd)
    win32api.SetCursorPos(point)
    hit = win32gui.WindowFromPoint(point)
    assert hit == hwnd or win32gui.IsChild(hwnd, hit), f"Button obstructed at {point}"
    win32api.mouse_event(win32con.MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
    win32api.mouse_event(win32con.MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)


def dark_title_bar(hwnd):
    get_attribute = ctypes.windll.dwmapi.DwmGetWindowAttribute
    get_attribute.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]
    caption = wintypes.DWORD()
    if get_attribute(hwnd, 35, ctypes.byref(caption), ctypes.sizeof(caption)) == 0:
        return caption.value == 0x202020
    for attribute in (20, 19):
        dark = wintypes.BOOL()
        if get_attribute(hwnd, attribute, ctypes.byref(dark), ctypes.sizeof(dark)) == 0 and dark.value:
            return True
    return False


def verify_tool_window(main, dialog, title):
    assert win32gui.GetWindow(dialog, win32con.GW_OWNER) == main, f"{title}: wrong owner"
    above = win32gui.GetWindow(main, win32con.GW_HWNDPREV)
    while above and above != dialog:
        above = win32gui.GetWindow(above, win32con.GW_HWNDPREV)
    assert above == dialog, f"{title}: behind main window"
    assert not win32gui.GetWindowLong(dialog, win32con.GWL_EXSTYLE) & win32con.WS_EX_TOPMOST
    assert dark_title_bar(dialog), f"{title}: DWM dark title bar disabled"


def verify(executable, animations, version):
    with tempfile.TemporaryDirectory(prefix="Kitsune installed UI ") as temp:
        data = Path(temp) / "Kitsune"
        data.mkdir()
        (data / "preferences.json").write_text(json.dumps({"settings": {
            "animations": animations, "close_to_tray": False, "minimize_to_tray": False,
        }}), encoding="utf-8")
        env = os.environ.copy()
        env["LOCALAPPDATA"] = temp
        started = time.perf_counter()
        app = subprocess.Popen([str(executable)], cwd=executable.parent, env=env)
        try:
            main = wait_for(lambda: find_window(app.pid, f"Kitsune — v{version}"), "main window", interval=0.02)
            visible_ms = (time.perf_counter() - started) * 1000
            process = psutil.Process(app.pid)
            time.sleep(2)
            idle_cpu = process.cpu_percent(interval=5)
            rss = process.memory_info().rss / 1024**2
            print(f"PERF version={version} animations={animations} visible_ms={visible_ms:.0f} "
                  f"idle_cpu_pct={idle_cpu:.2f} rss_mib={rss:.2f}", flush=True)
            win32gui.SetWindowPos(main, 0, 20, 20, 0, 0, win32con.SWP_NOSIZE)
            for x, name in ((470, "стратегии"), (645, "диагностика"), (819, "настройки")):
                title = f"Kitsune — {name}"
                for _ in range(2):
                    click_button(main, x)
                    dialog = wait_for(lambda: find_window(app.pid, title), title)
                    time.sleep(0.8)
                    assert find_window(app.pid, title) == dialog and not win32gui.IsIconic(dialog), title
                    verify_tool_window(main, dialog, title)
                    win32gui.PostMessage(dialog, win32con.WM_CLOSE, 0, 0)
                    wait_for(lambda: find_window(app.pid, title) is None, f"closing {title}")
            win32gui.PostMessage(main, win32con.WM_CLOSE, 0, 0)
            assert app.wait(timeout=10) == 0
            log = (data / "launcher.log").read_text(encoding="utf-8")
            assert "Tk callback failed" not in log, log
            print(f"PASS: installed EXE navigation, animations={animations}, three buttons opened twice")
            return visible_ms, idle_cpu, rss
        except Exception:
            log_path = data / "launcher.log"
            if log_path.is_file():
                print(log_path.read_text(encoding="utf-8", errors="replace")[-8000:])
            raise
        finally:
            if app.poll() is None:
                app.terminate()
                app.wait(timeout=10)


if __name__ == "__main__":
    USER32.SetProcessDPIAware()
    executable = Path(sys.argv[1]).resolve(strict=True)
    version = sys.argv[2]
    for animations in (False, True):
        samples = [verify(executable, animations, version) for _ in range(3)]
        startup, cpu, memory = map(median, zip(*samples))
        print(f"MEDIAN version={version} animations={animations} visible_ms={startup:.0f} "
              f"idle_cpu_pct={cpu:.2f} rss_mib={memory:.2f}", flush=True)
