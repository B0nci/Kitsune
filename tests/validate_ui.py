"""Windows UI smoke: construct and close the new diagnostics window; no engine start."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import kitsune_launcher as legacy
from kitsune_v37 import EliteLauncher37


def main():
    legacy.ctk.set_appearance_mode('dark')
    legacy.ctk.set_default_color_theme('dark-blue')
    app = EliteLauncher37()
    try:
        app.update_idletasks()
        app.open_diagnostics()
        app.open_advanced()
        app.update_idletasks()
        assert app.alive(app.advanced_dialog)
        assert app.service_menu.get() in ('YouTube', 'Discord', 'Игры (Steam)')
        assert app.group.job is None
        app.open_game_diagnostics()
        app.update_idletasks()
        assert app.alive(app.game_dialog)
        assert app.game_stop is None
        app.close_game_diagnostics()
        assert app.game_dialog is None
        app.close_advanced()
        assert app.advanced_dialog is None
        print('PASS: 3.7 main and extended diagnostics UI opened and closed')
    finally:
        app.destroy_app()


if __name__ == '__main__':
    main()
