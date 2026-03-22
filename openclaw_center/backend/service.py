from __future__ import annotations

import json
import os
import platform
import threading
import time
from pathlib import Path
from typing import Any
from uuid import uuid4

from .cli import OpenClawCLI
from .store import StateStore, now_iso


class CommandCenterService:
    def __init__(self) -> None:
        self.cli = OpenClawCLI()
        self.store = StateStore()
        self.stream_buffers: dict[str, dict[str, Any]] = {}
        self._tick_thread = threading.Thread(target=self._tick_loop, daemon=True)
        self._tick_thread.start()

    def dashboard(self) -> dict[str, Any]:
        gateway = self.cli.gateway_status()
        overall = self.cli.overall_status()
        models = self.cli.models()
        plugins = self.cli.plugins()
        logs = self.cli.logs(200)
        sessions = self.store.sessions()
        tasks = self.store.tasks()
        active_agent = self.cli.agents()[0]
        resource = self.resource_snapshot(len(tasks), len(logs))
        return {
            'bridge': self.cli.base_info(),
            'gateway': gateway,
            'overallStatus': overall,
            'models': models,
            'plugins': plugins,
            'services': [
                {'id': 'gateway', 'name': 'OpenClaw Gateway', 'status': gateway.get('status', 'stopped'), 'critical': True, 'detail': gateway.get('detail', '')},
                {'id': 'cli', 'name': 'OpenClaw CLI', 'status': 'running' if self.cli.available() else 'stopped', 'critical': True, 'detail': self.cli.binary or 'binary missing'},
            ],
            'configRaw': self.cli.read_raw_config(),
            'sessions': sessions,
            'tasks': tasks,
            'logs': logs,
            'resource': resource,
            'currentAgent': active_agent,
            'currentModel': models.get('active', 'unknown'),
        }

    def resource_snapshot(self, queue_depth: int, log_entries: int) -> dict[str, Any]:
        memory_total = 0
        memory_used = 0
        meminfo = Path('/proc/meminfo')
        if meminfo.exists():
            values = {}
            for line in meminfo.read_text(encoding='utf-8').splitlines():
                if ':' not in line:
                    continue
                key, value = line.split(':', 1)
                values[key.strip()] = int(value.strip().split()[0])
            total = values.get('MemTotal', 0)
            available = values.get('MemAvailable', 0)
            memory_total = total // 1024
            memory_used = (total - available) // 1024
        load1 = os.getloadavg()[0] if hasattr(os, 'getloadavg') else 0.0
        return {
            'cpuLoadPercent': min(100, round(load1 * 25)),
            'memoryUsedMb': memory_used,
            'memoryTotalMb': memory_total,
            'uptimeSeconds': round(time.time() - ps_start_time),
            'queueDepth': queue_depth,
            'logEntries': log_entries,
            'platform': platform.platform(),
        }

    def create_session(self, title: str) -> dict[str, Any]:
        return self.store.create_session(title)

    def create_task(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self.store.create_task(
            payload['title'],
            payload['description'],
            payload.get('priority', 'medium'),
            payload.get('source', 'manual'),
            payload.get('linked_session_id'),
            payload.get('linked_message_id'),
        )

    def service_action(self, action: str) -> dict[str, Any]:
        result = self.cli.gateway_action(action)
        return {'ok': result.ok, 'stdout': result.stdout, 'stderr': result.stderr, 'returncode': result.returncode}

    def plugin_action(self, plugin_id: str, enabled: bool) -> dict[str, Any]:
        result = self.cli.plugin_action(plugin_id, enabled)
        return {'ok': result.ok, 'stdout': result.stdout, 'stderr': result.stderr, 'returncode': result.returncode}

    def switch_model(self, model_id: str) -> dict[str, Any]:
        result = self.cli.switch_model(model_id)
        return {'ok': result.ok, 'stdout': result.stdout, 'stderr': result.stderr, 'returncode': result.returncode, 'model': model_id}

    def save_config_raw(self, text: str) -> dict[str, Any]:
        return self.cli.write_raw_config(text)

    def logs(self, query: str = '') -> list[dict[str, Any]]:
        logs = self.cli.logs(300)
        query_lower = query.lower().strip()
        if not query_lower:
            return logs
        return [entry for entry in logs if query_lower in entry['message'].lower() or query_lower in entry['service'].lower()]

    def start_stream(self, session_id: str, message: str, agent_id: str | None = None) -> str:
        dashboard = self.dashboard()
        agent = agent_id or dashboard['currentAgent'] or 'main'
        model = dashboard['currentModel'] or 'unknown'
        self.store.append_message(session_id, 'user', message, agent, model)
        stream_id = str(uuid4())
        self.stream_buffers[stream_id] = {'queue': [], 'done': False, 'session_id': session_id, 'agent': agent, 'model': model, 'full_text': ''}

        def emit(event: dict[str, Any]) -> None:
            buffer = self.stream_buffers[stream_id]
            buffer['queue'].append(event)
            if event['type'] == 'chunk':
                buffer['full_text'] += event.get('data', '')
            if event['type'] == 'done':
                self.store.append_message(session_id, 'assistant', buffer['full_text'].strip(), agent, model)
                buffer['done'] = True

        self.cli.stream_agent(stream_id, session_id, agent, message, emit)
        return stream_id

    def poll_stream(self, stream_id: str) -> dict[str, Any]:
        buffer = self.stream_buffers.get(stream_id)
        if not buffer:
            return {'events': [], 'done': True}
        events = list(buffer['queue'])
        buffer['queue'].clear()
        if buffer['done'] and not events:
            self.stream_buffers.pop(stream_id, None)
            return {'events': [], 'done': True}
        return {'events': events, 'done': buffer['done']}

    def stop_stream(self, stream_id: str) -> dict[str, Any]:
        return {'stopped': self.cli.stop_stream(stream_id)}

    def regenerate(self, session_id: str) -> dict[str, Any]:
        content = self.store.replace_last_assistant(session_id)
        return {'content': content}

    def _tick_loop(self) -> None:
        while True:
            self.store.tick_tasks()
            time.sleep(8)


ps_start_time = time.time()
