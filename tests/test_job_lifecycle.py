"""Exercise the launcher stop path without creating a GUI or touching a driver."""
import ast
from ctypes import wintypes
from enum import Enum
from pathlib import Path
from types import SimpleNamespace
import logging
import os
import unittest
from unittest.mock import Mock

SOURCE = ast.parse((Path(__file__).resolve().parents[1] / "kitsune_launcher.py").read_text(encoding="utf-8"))


def method(name, namespace):
    node = next(n for n in ast.walk(SOURCE) if isinstance(n, ast.FunctionDef) and n.name == name)
    exec(compile(ast.Module(body=[node], type_ignores=[]), "kitsune_launcher.py", "exec"), namespace)
    return namespace[name]


class State(Enum):
    IDLE = 0
    STARTING = 1
    ACTIVE = 2
    STOPPING = 3
    ERROR = 4


class JobLifecycleTests(unittest.TestCase):
    def test_stop_terminates_only_owned_job_immediately(self):
        group = Mock()
        app = SimpleNamespace(group=group, set_state=Mock())
        clock = Mock()
        clock.monotonic.return_value = 10
        begin_stop = method("begin_stop", {"time": clock, "State": State, "STOP_TIMEOUT": 10})
        begin_stop(app)
        group.terminate.assert_called_once_with()
        group.request_stop.assert_not_called()
        self.assertEqual(app.deadline, 20)

    def test_no_job_does_not_terminate(self):
        group = Mock(job=None)
        app = SimpleNamespace(group=group, set_state=Mock())
        begin_stop = method("begin_stop", {"State": State})
        begin_stop(app)
        group.terminate.assert_not_called()
        app.set_state.assert_called_once_with(State.IDLE)

    def test_switch_waits_after_closing_old_group(self):
        bat = Path("next.bat")
        group = Mock()
        app = SimpleNamespace(group=group, pending=bat, closing=False, launch=Mock())
        finish_stop = method("finish_stop", {
            "time": SimpleNamespace(monotonic=lambda: 10), "SWITCH_PAUSE": 0.35,
        })
        finish_stop(app)
        group.close.assert_called_once_with()
        app.launch.assert_not_called()
        self.assertIs(app.pending, bat)
        self.assertAlmostEqual(app.deadline, 10.35)

    def test_dll_retry_accepts_both_exit_code_forms_once(self):
        retry = method("retry_dll_start", {
            "time": SimpleNamespace(monotonic=lambda: 11), "Path": Path, "State": State,
            "START_TIMEOUT": 45, "DLL_RETRY_WINDOW": 2, "DLL_RETRY_PAUSE": 0.65,
            "STATUS_DLL_INIT_FAILED": 0xC0000142, "logger": Mock(),
        })
        for code in (-1073741502, 0xC0000142, 1):
            with self.subTest(code=code):
                group = Mock()
                group.exit_code.return_value = code
                app = SimpleNamespace(group=group, current_preset="next.bat",
                                      deadline=55, closing=False, dll_retry_used=False,
                                      pending=None, set_state=Mock())
                self.assertEqual(retry(app, []), code != 1)
                if code != 1:
                    group.close.assert_called_once_with()
                    self.assertEqual(app.pending, Path("next.bat"))
                    self.assertAlmostEqual(app.deadline, 11.65)
                    app.dll_retry_used = True
                    app.deadline = 55
                    self.assertFalse(retry(app, []))
                else:
                    group.close.assert_not_called()

    def test_termination_targets_owned_job(self):
        api = Mock()
        group = SimpleNamespace(job=object())
        terminate = method("terminate", {"win32job": api})
        terminate(group)
        api.TerminateJobObject.assert_called_once_with(group.job, 0)

if __name__ == "__main__":
    unittest.main()
