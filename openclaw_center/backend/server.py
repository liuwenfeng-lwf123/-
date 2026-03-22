from __future__ import annotations

import json
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from .service import CommandCenterService


class BackendServer:
    def __init__(self, host: str = '127.0.0.1', port: int = 3765) -> None:
        self.host = host
        self.port = port
        self.service = CommandCenterService()
        self.httpd = ThreadingHTTPServer((host, port), self._handler_factory())
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.base_url = f'http://{host}:{port}'

    def start(self) -> None:
        self.thread.start()

    def stop(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()
        self.thread.join(timeout=2)

    def _handler_factory(self):
        service = self.service

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):  # noqa: N802
                parsed = urlparse(self.path)
                query = parse_qs(parsed.query)
                if parsed.path == '/api/dashboard':
                    return self._json(service.dashboard())
                if parsed.path == '/api/logs':
                    return self._json(service.logs(query.get('query', [''])[0]))
                if parsed.path.startswith('/api/chat/streams/'):
                    stream_id = parsed.path.rsplit('/', 1)[-1]
                    return self._json(service.poll_stream(stream_id))
                self.send_error(HTTPStatus.NOT_FOUND)

            def do_POST(self):  # noqa: N802
                parsed = urlparse(self.path)
                data = self._body()
                if parsed.path == '/api/sessions':
                    return self._json(service.create_session(data.get('title', '新会话')))
                if parsed.path == '/api/tasks':
                    return self._json(service.create_task(data))
                if parsed.path == '/api/services/action':
                    return self._json(service.service_action(data['action']))
                if parsed.path == '/api/plugins/action':
                    return self._json(service.plugin_action(data['plugin_id'], bool(data['enabled'])))
                if parsed.path == '/api/models/activate':
                    return self._json(service.switch_model(data['model_id']))
                if parsed.path == '/api/config/save':
                    return self._json(service.save_config_raw(data['text']))
                if parsed.path == '/api/chat/start':
                    return self._json({'stream_id': service.start_stream(data['session_id'], data['message'], data.get('agent_id'))})
                if parsed.path == '/api/chat/stop':
                    return self._json(service.stop_stream(data['stream_id']))
                if parsed.path == '/api/chat/regenerate':
                    return self._json(service.regenerate(data['session_id']))
                self.send_error(HTTPStatus.NOT_FOUND)

            def log_message(self, format: str, *args):  # noqa: A003
                return

            def _body(self):
                length = int(self.headers.get('Content-Length', '0'))
                if length == 0:
                    return {}
                raw = self.rfile.read(length).decode('utf-8')
                return json.loads(raw)

            def _json(self, payload, status: int = 200):
                body = json.dumps(payload, ensure_ascii=False).encode('utf-8')
                self.send_response(status)
                self.send_header('Content-Type', 'application/json; charset=utf-8')
                self.send_header('Content-Length', str(len(body)))
                self.send_header('Cache-Control', 'no-store')
                self.end_headers()
                self.wfile.write(body)

        return Handler
