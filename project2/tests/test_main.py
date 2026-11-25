import runpy
from unittest.mock import MagicMock

import pytest

import main


def test_check_dependencies_all_present(monkeypatch):
    mock_error = MagicMock()
    monkeypatch.setattr(main.importlib.util, "find_spec", lambda name: object())
    monkeypatch.setattr(main.messagebox, "showerror", mock_error)

    main.check_dependencies()

    mock_error.assert_not_called()


def test_check_dependencies_missing_exits(monkeypatch):
    mock_root = MagicMock()
    mock_error = MagicMock()

    def fake_find_spec(name):
        return None if name == "seaborn" else object()

    monkeypatch.setattr(main.importlib.util, "find_spec", fake_find_spec)
    monkeypatch.setattr(main.tk, "Tk", lambda: mock_root)
    monkeypatch.setattr(main.messagebox, "showerror", mock_error)

    with pytest.raises(SystemExit) as exc_info:
        main.check_dependencies()

    assert exc_info.value.code == 1
    mock_error.assert_called_once()
    assert "seaborn" in mock_error.call_args[0][1]
    mock_root.withdraw.assert_called_once()
    mock_root.destroy.assert_called_once()


def test_main_runs_ui_mainloop(monkeypatch):
    mock_mainloop = MagicMock()
    monkeypatch.setattr(main.ui.app, "mainloop", mock_mainloop)

    runpy.run_module("main", run_name="__main__")

    mock_mainloop.assert_called_once_with()