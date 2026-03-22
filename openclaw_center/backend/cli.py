from __future__ import annotations

import json
import os
import queue
import shlex
import shutil
import subprocess
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable


@dataclass
class CommandResult:
    cmd: list[str]
    returncode: int
    stdout: str
    stderr: str

    @property
    def ok(self) -> bool:
        return self.returncode == 0


class OpenClawCLI:
    def __init__(self) -> None:
        self.binary = shutil.which('openclaw')
        self.config_path = Path.home() / '.openclaw' / 'openclaw.json'
        self.state_dir = Path(os.environ.get('OPENCLAW_STATE_DIR', Path.home() / '.openclaw'))
        self.logs_dir = self.state_dir / 'logs'
        self.extensions_dir = self.state_dir / 'extensions'
        self._stream_processes: dict[str, subprocess.Popen[str]] = {}
        self._stream_lock = threading.Lock()

    def available(self) -> bool:
        return self.binary is not None

    def base_info(self) -> dict:
        return {
            'available': self.available(),
            'binary': self.binary,
            'configPath': str(self.config_path),
            'stateDir': str(self.state_dir),
            'logsDir': str(self.logs_dir),
        }

    def run(self, *args: str, timeout: float = 20.0, check: bool = False) -> CommandResult:
        if not self.binary:
            return CommandResult(['openclaw', *args], 127, '', 'openclaw binary not found on PATH')

        cmd = [self.binary, *args]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        result = CommandResult(cmd, proc.returncode, proc.stdout.strip(), proc.stderr.strip())
        if check and not result.ok:
            raise RuntimeError(self.render_error(result))
        return result

    def render_error(self, result: CommandResult) -> str:
        stderr = result.stderr or result.stdout or 'Unknown error'
        return f"{' '.join(shlex.quote(part) for part in result.cmd)} -> {stderr}"

    def read_raw_config(self) -> str:
        if self.config_path.exists():
            return self.config_path.read_text(encoding='utf-8')
        return '{}\n'

    def write_raw_config(self, text: str) -> dict:
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        backup = self.config_path.with_suffix('.json.bak')
        if self.config_path.exists():
            backup.write_text(self.config_path.read_text(encoding='utf-8'), encoding='utf-8')
        self.config_path.write_text(text, encoding='utf-8')
        return {'saved': True, 'path': str(self.config_path), 'backup': str(backup) if backup.exists() else None}

    def get_config_value(self, path: str) -> str | None:
        result = self.run('config', 'get', path)
        if result.ok and result.stdout:
            return result.stdout
        return None

    def set_config_value(self, path: str, value: str) -> CommandResult:
        return self.run('config', 'set', path, value)

    def gateway_action(self, action: str) -> CommandResult:
        return self.run('gateway', action, '--json')

    def gateway_status(self) -> dict:
        result = self.run('gateway', 'status', '--json')
        if result.ok and result.stdout:
            try:
                data = json.loads(result.stdout)
                if isinstance(data, dict):
                    return data
            except json.JSONDecodeError:
                pass
        plain = self.run('gateway', 'status')
        text = plain.stdout or plain.stderr
        lowered = text.lower()
        return {
            'ok': plain.ok,
            'status': 'running' if 'running' in lowered or 'healthy' in lowered else 'stopped',
            'detail': text,
        }

    def overall_status(self) -> dict:
        result = self.run('status')
        text = result.stdout or result.stderr
        return {
            'ok': result.ok,
            'text': text,
            'lines': [line for line in text.splitlines() if line.strip()],
        }

    def logs(self, limit: int = 200) -> list[dict]:
        json_result = self.run('logs', '--json', '--limit', str(limit), timeout=30.0)
        if json_result.ok and json_result.stdout:
            try:
                parsed = json.loads(json_result.stdout)
                if isinstance(parsed, list):
                    return [self._normalize_log(item) for item in parsed]
                if isinstance(parsed, dict) and isinstance(parsed.get('items'), list):
                    return [self._normalize_log(item) for item in parsed['items']]
            except json.JSONDecodeError:
                pass
        plain = self.run('logs', '--limit', str(limit), timeout=30.0)
        source = plain.stdout or plain.stderr
        logs = []
        for index, line in enumerate(source.splitlines()):
            line = line.strip()
            if not line:
                continue
            logs.append({
                'id': f'cli-{index}',
                'level': 'error' if 'error' in line.lower() else 'warn' if 'warn' in line.lower() else 'info',
                'service': 'openclaw',
                'message': line,
                'timestamp': '',
            })
        return logs

    def models(self) -> dict:
        status = self.run('models', 'list')
        active = self.get_config_value('agents.defaults.model.primary') or 'unknown'
        items = []
        for raw in (status.stdout or '').splitlines():
            line = raw.strip()
            if not line:
                continue
            items.append({
                'id': line.split()[0],
                'label': line,
                'active': active in line,
            })
        if not items and active:
            items.append({'id': active, 'label': active, 'active': True})
        return {'active': active, 'items': items, 'ok': status.ok, 'detail': status.stdout or status.stderr}

    def switch_model(self, model_id: str) -> CommandResult:
        return self.set_config_value('agents.defaults.model.primary', json.dumps(model_id))

    def plugins(self) -> list[dict]:
        result = self.run('plugins', 'list')
        items = []
        for raw in (result.stdout or '').splitlines():
            line = raw.strip()
            if not line:
                continue
            lower = line.lower()
            plugin_id = line.split()[0]
            items.append({
                'id': plugin_id,
                'label': line,
                'enabled': 'enabled' in lower or 'active' in lower,
                'status': 'active' if 'enabled' in lower or 'active' in lower else 'disabled',
            })
        return items

    def plugin_action(self, plugin_id: str, enabled: bool) -> CommandResult:
        return self.run('plugins', 'enable' if enabled else 'disable', plugin_id)

    def agents(self) -> list[str]:
        value = self.get_config_value('agents.list')
        if value:
            try:
                parsed = json.loads(value)
                if isinstance(parsed, list):
                    ids = [str(item.get('id')) for item in parsed if isinstance(item, dict) and item.get('id')]
                    if ids:
                        return ids
            except json.JSONDecodeError:
                pass
        fallback = self.get_config_value('agents.defaults.id')
        return [fallback] if fallback else ['main']

    def stream_agent(self, stream_id: str, session_id: str, agent_id: str, message: str, emit: Callable[[dict], None]) -> None:
        if not self.binary:
            emit({'type': 'error', 'data': 'openclaw binary not found on PATH'})
            emit({'type': 'done'})
            return

        cmd = [self.binary, 'agent', '--session-id', session_id, '--agent', agent_id, '--message', message]
        gateway_status = self.gateway_status().get('status', '')
        if gateway_status != 'running':
            cmd.insert(2, '--local')

        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
        with self._stream_lock:
            self._stream_processes[stream_id] = proc

        def worker() -> None:
            try:
                assert proc.stdout is not None
                for chunk in iter(proc.stdout.readline, ''):
                    emit({'type': 'chunk', 'data': chunk})
                proc.wait(timeout=5)
                if proc.returncode == 0:
                    emit({'type': 'done'})
                else:
                    emit({'type': 'error', 'data': f'openclaw agent exited with code {proc.returncode}'})
                    emit({'type': 'done'})
            except Exception as exc:  # noqa: BLE001
                emit({'type': 'error', 'data': str(exc)})
                emit({'type': 'done'})
            finally:
                with self._stream_lock:
                    self._stream_processes.pop(stream_id, None)

        threading.Thread(target=worker, daemon=True).start()

    def stop_stream(self, stream_id: str) -> bool:
        with self._stream_lock:
            proc = self._stream_processes.get(stream_id)
        if not proc:
            return False
        proc.terminate()
        return True

    def _normalize_log(self, item: dict) -> dict:
        return {
            'id': str(item.get('id') or item.get('ts') or item.get('time') or id(item)),
            'level': str(item.get('level') or 'info').lower(),
            'service': str(item.get('service') or item.get('source') or 'openclaw'),
            'message': str(item.get('message') or item.get('msg') or item),
            'timestamp': str(item.get('timestamp') or item.get('time') or item.get('ts') or ''),
        }
