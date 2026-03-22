from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any
from uuid import uuid4


def now_iso() -> str:
    return datetime.utcnow().isoformat(timespec='seconds') + 'Z'


@dataclass
class StateStore:
    root: Path = field(default_factory=lambda: Path.home() / '.openclaw-command-center')

    def __post_init__(self) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        self.data_path = self.root / 'state.json'
        if not self.data_path.exists():
            self._write(self._default_state())

    def _default_state(self) -> dict[str, Any]:
        return {
            'sessions': [
                {
                    'id': 'welcome',
                    'title': '欢迎来到指挥中心',
                    'created_at': now_iso(),
                    'updated_at': now_iso(),
                    'messages': [
                        {
                            'id': 'welcome-msg',
                            'role': 'assistant',
                            'content': '已切换为真实 OpenClaw CLI 桥接；如果本机已安装并配置 openclaw，可直接开始对话与控制。',
                            'created_at': now_iso(),
                            'agent': 'main',
                            'model': 'unknown',
                        }
                    ],
                }
            ],
            'tasks': [],
            'last_agent': 'main',
            'last_model': 'unknown',
        }

    def _read(self) -> dict[str, Any]:
        return json.loads(self.data_path.read_text(encoding='utf-8'))

    def _write(self, data: dict[str, Any]) -> None:
        self.data_path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding='utf-8')

    def get_state(self) -> dict[str, Any]:
        return self._read()

    def sessions(self) -> list[dict[str, Any]]:
        return self._read()['sessions']

    def save_sessions(self, sessions: list[dict[str, Any]]) -> list[dict[str, Any]]:
        data = self._read()
        data['sessions'] = sessions
        self._write(data)
        return sessions

    def tasks(self) -> list[dict[str, Any]]:
        return self._read()['tasks']

    def save_tasks(self, tasks: list[dict[str, Any]]) -> list[dict[str, Any]]:
        data = self._read()
        data['tasks'] = tasks
        self._write(data)
        return tasks

    def create_session(self, title: str) -> dict[str, Any]:
        sessions = self.sessions()
        session = {
            'id': str(uuid4()),
            'title': title or '新会话',
            'created_at': now_iso(),
            'updated_at': now_iso(),
            'messages': [],
        }
        sessions.insert(0, session)
        self.save_sessions(sessions)
        return session

    def append_message(self, session_id: str, role: str, content: str, agent: str, model: str) -> dict[str, Any]:
        sessions = self.sessions()
        for session in sessions:
            if session['id'] != session_id:
                continue
            message = {
                'id': str(uuid4()),
                'role': role,
                'content': content,
                'created_at': now_iso(),
                'agent': agent,
                'model': model,
            }
            session['messages'].append(message)
            session['updated_at'] = now_iso()
            if len(session['messages']) == 1 and role == 'user':
                session['title'] = content[:24] or session['title']
            self.save_sessions(sessions)
            return message
        raise KeyError(session_id)

    def replace_last_assistant(self, session_id: str) -> str | None:
        sessions = self.sessions()
        for session in sessions:
            if session['id'] != session_id:
                continue
            last_user = next((m for m in reversed(session['messages']) if m['role'] == 'user'), None)
            if not last_user:
                return None
            session['messages'] = [m for m in session['messages'] if not (m['role'] == 'assistant' and m['created_at'] >= last_user['created_at'])]
            session['updated_at'] = now_iso()
            self.save_sessions(sessions)
            return str(last_user['content'])
        return None

    def create_task(self, title: str, description: str, priority: str, source: str, linked_session_id: str | None = None, linked_message_id: str | None = None) -> dict[str, Any]:
        tasks = self.tasks()
        task = {
            'id': str(uuid4()),
            'title': title,
            'description': description,
            'priority': priority,
            'source': source,
            'status': 'queued',
            'created_at': now_iso(),
            'updated_at': now_iso(),
            'linked_session_id': linked_session_id,
            'linked_message_id': linked_message_id,
        }
        tasks.insert(0, task)
        self.save_tasks(tasks)
        return task

    def tick_tasks(self) -> list[dict[str, Any]]:
        tasks = self.tasks()
        if tasks:
            task = tasks[0]
            if task['status'] == 'queued':
                task['status'] = 'running'
                task['updated_at'] = now_iso()
            elif task['status'] == 'running':
                task['status'] = 'completed'
                task['updated_at'] = now_iso()
            self.save_tasks(tasks)
        return tasks
