from .backend.server import BackendServer
from .ui.app import CommandCenterApp


def main() -> None:
    backend = BackendServer()
    backend.start()
    try:
        app = CommandCenterApp(base_url=backend.base_url)
        app.run()
    finally:
        backend.stop()


if __name__ == '__main__':
    main()
