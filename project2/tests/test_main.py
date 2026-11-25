from unittest.mock import MagicMock

import main


def test_main_starts_app_and_mainloop(monkeypatch):
    mock_instance = MagicMock()
    mock_app_cls = MagicMock(return_value=mock_instance)

    monkeypatch.setattr(main, "DataStudioApp", mock_app_cls)

    main.main()

    mock_app_cls.assert_called_once_with()
    mock_instance.mainloop.assert_called_once_with()