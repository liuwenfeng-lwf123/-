from __future__ import annotations

import sys

from .backend.server import BackendServer


def main() -> None:
    try:
        from .ui_qt.app import run_qt_app
    except Exception as exc:  # noqa: BLE001
        print('PySide6 / Qt UI is not available in this environment.')
        print(f'Import error: {exc}')
        print('Install Qt dependencies on the real machine with: python3 -m pip install -r requirements-qt.txt')
        raise SystemExit(1) from exc

    backend = BackendServer()
    backend.start()
    try:
        run_qt_app(backend.base_url)
    finally:
        backend.stop()


if __name__ == '__main__':
    main()
