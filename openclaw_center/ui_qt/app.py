from __future__ import annotations

import json
import sys
import threading
import time
from dataclasses import dataclass
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from PySide6.QtCore import QTimer, Qt, Signal, QObject
from PySide6.QtGui import QAction, QTextCursor
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QPlainTextEdit,
    QSizePolicy,
    QSplitter,
    QTabWidget,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)


class ApiClient:
    def __init__(self, base_url: str) -> None:
        self.base_url = base_url.rstrip('/')

    def get(self, path: str):
        with urlopen(f'{self.base_url}{path}') as response:
            return json.loads(response.read().decode('utf-8'))

    def post(self, path: str, payload: dict):
        data = json.dumps(payload, ensure_ascii=False).encode('utf-8')
        req = Request(f'{self.base_url}{path}', data=data, headers={'Content-Type': 'application/json'}, method='POST')
        with urlopen(req) as response:
            return json.loads(response.read().decode('utf-8'))


class StreamBridge(QObject):
    chunk = Signal(str)
    finished = Signal()
    failed = Signal(str)

    def __init__(self, api: ApiClient, stream_id: str) -> None:
        super().__init__()
        self.api = api
        self.stream_id = stream_id
        self.running = True

    def stop(self) -> None:
        self.running = False

    def run(self) -> None:
        while self.running and self.stream_id:
            payload = self.api.get(f'/api/chat/streams/{self.stream_id}')
            for event in payload.get('events', []):
                if event['type'] == 'chunk':
                    self.chunk.emit(event.get('data', ''))
                elif event['type'] == 'error':
                    self.failed.emit(event.get('data', ''))
                elif event['type'] == 'done':
                    self.finished.emit()
                    return
            if payload.get('done'):
                self.finished.emit()
                return
            time.sleep(0.25)


class MainWindow(QMainWindow):
    def __init__(self, base_url: str) -> None:
        super().__init__()
        self.api = ApiClient(base_url)
        self.dashboard = {}
        self.active_session_id = ''
        self.stream_id = ''
        self.stream_bridge: StreamBridge | None = None
        self.stream_thread: threading.Thread | None = None

        self.setWindowTitle('OpenClaw Command Center · Qt Edition')
        self.resize(1640, 980)
        self.setMinimumSize(1360, 860)
        self._apply_theme()
        self._build_ui()
        self._refresh_all()

        self.refresh_timer = QTimer(self)
        self.refresh_timer.timeout.connect(self._refresh_all)
        self.refresh_timer.start(5000)

    def _apply_theme(self) -> None:
        self.setStyleSheet(
            """
            QWidget { background: #09111d; color: #eaf2ff; font-family: Inter, Arial, sans-serif; }
            QMainWindow { background: #09111d; }
            QFrame#Card { background: #101a2b; border: 1px solid #22334c; border-radius: 16px; }
            QLabel#Title { font-size: 24px; font-weight: 700; }
            QLabel#Muted { color: #8fa4c0; }
            QListWidget, QTreeWidget, QPlainTextEdit, QLineEdit, QComboBox {
                background: #0d1727; border: 1px solid #22334c; border-radius: 12px; padding: 8px;
            }
            QPushButton {
                background: #152740; border: 1px solid #294160; border-radius: 12px; padding: 10px 14px;
            }
            QPushButton:hover { background: #1a3254; }
            QPushButton#Primary { background: #71c7ff; color: #08111b; border: none; font-weight: 700; }
            QPushButton#Danger { background: #3d1e22; color: #ff9088; border: 1px solid #6c2a32; }
            QTabWidget::pane { border: none; }
            QTabBar::tab { background: #13243b; color: #8fa4c0; padding: 10px 16px; border-top-left-radius: 10px; border-top-right-radius: 10px; }
            QTabBar::tab:selected { background: #182d49; color: #ffffff; }
            """
        )

    def _build_ui(self) -> None:
        root = QWidget()
        self.setCentralWidget(root)
        root_layout = QVBoxLayout(root)
        root_layout.setContentsMargins(18, 18, 18, 18)
        root_layout.setSpacing(14)

        header = QFrame(objectName='Card')
        header_layout = QHBoxLayout(header)
        title_box = QVBoxLayout()
        title = QLabel('OpenClaw Command Center')
        title.setObjectName('Title')
        subtitle = QLabel('Qt / PySide6 第一阶段产品骨架：聊天优先，控制并列。')
        subtitle.setObjectName('Muted')
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        header_layout.addLayout(title_box)
        header_layout.addStretch(1)
        self.connection_chip = QLabel('启动中')
        self.connection_chip.setStyleSheet('padding: 10px 14px; background: #152740; border-radius: 14px;')
        header_layout.addWidget(self.connection_chip)
        root_layout.addWidget(header)

        main_split = QSplitter(Qt.Horizontal)
        root_layout.addWidget(main_split, 1)

        left = self._build_left_panel()
        center = self._build_center_panel()
        right = self._build_right_panel()

        main_split.addWidget(left)
        main_split.addWidget(center)
        main_split.addWidget(right)
        main_split.setSizes([260, 860, 420])

    def _build_left_panel(self) -> QWidget:
        panel = QFrame(objectName='Card')
        layout = QVBoxLayout(panel)
        head = QHBoxLayout()
        head.addWidget(QLabel('会话'))
        new_button = QPushButton('新建会话')
        new_button.setObjectName('Primary')
        new_button.clicked.connect(self._create_session)
        head.addWidget(new_button)
        layout.addLayout(head)

        self.session_list = QListWidget()
        self.session_list.itemSelectionChanged.connect(self._on_session_changed)
        layout.addWidget(self.session_list, 1)

        self.quick_status = QLabel('CLI: --\nGateway: --\nModel: --\nAgent: --')
        self.quick_status.setObjectName('Muted')
        layout.addWidget(self.quick_status)
        return panel

    def _build_center_panel(self) -> QWidget:
        panel = QFrame(objectName='Card')
        layout = QVBoxLayout(panel)

        top = QHBoxLayout()
        self.model_label = QLabel('模型: --')
        self.agent_label = QLabel('Agent: --')
        top.addWidget(self.model_label)
        top.addWidget(self.agent_label)
        top.addStretch(1)
        regen = QPushButton('重新生成')
        regen.clicked.connect(self._regenerate)
        stop = QPushButton('停止生成')
        stop.setObjectName('Danger')
        stop.clicked.connect(self._stop_stream)
        top.addWidget(regen)
        top.addWidget(stop)
        layout.addLayout(top)

        self.chat_view = QPlainTextEdit()
        self.chat_view.setReadOnly(True)
        layout.addWidget(self.chat_view, 1)

        composer = QHBoxLayout()
        self.input_box = QPlainTextEdit()
        self.input_box.setPlaceholderText('直接对 OpenClaw 发第一条消息……')
        self.input_box.setMaximumHeight(140)
        composer.addWidget(self.input_box, 1)
        send_col = QVBoxLayout()
        send = QPushButton('发送消息')
        send.setObjectName('Primary')
        send.clicked.connect(self._send_message)
        to_task = QPushButton('转为任务')
        to_task.clicked.connect(self._message_to_task)
        send_col.addWidget(send)
        send_col.addWidget(to_task)
        send_col.addStretch(1)
        composer.addLayout(send_col)
        layout.addLayout(composer)
        return panel

    def _build_right_panel(self) -> QWidget:
        panel = QFrame(objectName='Card')
        layout = QVBoxLayout(panel)
        self.right_tabs = QTabWidget()
        layout.addWidget(self.right_tabs, 1)

        self.control_tab = QWidget()
        control_layout = QVBoxLayout(self.control_tab)
        self.service_text = QPlainTextEdit()
        self.service_text.setReadOnly(True)
        control_layout.addWidget(self.service_text)
        self.model_tree = QTreeWidget()
        self.model_tree.setHeaderLabels(['模型', '状态'])
        control_layout.addWidget(self.model_tree)
        self.plugin_tree = QTreeWidget()
        self.plugin_tree.setHeaderLabels(['插件', '状态'])
        control_layout.addWidget(self.plugin_tree)
        row = QHBoxLayout()
        for label, action in [('启动', 'start'), ('停止', 'stop'), ('重启', 'restart')]:
            btn = QPushButton(label)
            if action in {'stop', 'restart'}:
                btn.setObjectName('Danger')
            btn.clicked.connect(lambda _checked=False, current=action: self._service_action(current))
            row.addWidget(btn)
        control_layout.addLayout(row)
        row2 = QHBoxLayout()
        switch_btn = QPushButton('切换模型')
        switch_btn.clicked.connect(self._switch_model)
        enable_btn = QPushButton('启用插件')
        enable_btn.clicked.connect(lambda: self._toggle_plugin(True))
        disable_btn = QPushButton('停用插件')
        disable_btn.setObjectName('Danger')
        disable_btn.clicked.connect(lambda: self._toggle_plugin(False))
        row2.addWidget(switch_btn)
        row2.addWidget(enable_btn)
        row2.addWidget(disable_btn)
        control_layout.addLayout(row2)
        self.right_tabs.addTab(self.control_tab, '服务 / 模型 / 插件')

        self.log_tab = QWidget()
        log_layout = QVBoxLayout(self.log_tab)
        search_row = QHBoxLayout()
        self.log_query = QLineEdit()
        self.log_query.setPlaceholderText('搜索日志…')
        search_row.addWidget(self.log_query)
        search_button = QPushButton('查询日志')
        search_button.clicked.connect(self._refresh_logs)
        search_row.addWidget(search_button)
        log_layout.addLayout(search_row)
        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        log_layout.addWidget(self.log_view, 1)
        self.right_tabs.addTab(self.log_tab, '日志')

        return panel

    def _refresh_all(self) -> None:
        self.dashboard = self.api.get('/api/dashboard')
        bridge_ok = self.dashboard['bridge']['available']
        gateway_ok = self.dashboard['gateway'].get('status') == 'running'
        self.connection_chip.setText('OpenClaw 已连接' if bridge_ok else '未检测到 openclaw')
        self.quick_status.setText(
            f"CLI: {'在线' if bridge_ok else '缺失'}\n"
            f"Gateway: {'运行中' if gateway_ok else '未运行'}\n"
            f"Model: {self.dashboard['currentModel']}\n"
            f"Agent: {self.dashboard['currentAgent']}"
        )
        self.model_label.setText(f"模型: {self.dashboard['currentModel']}")
        self.agent_label.setText(f"Agent: {self.dashboard['currentAgent']}")
        self._refresh_sessions()
        self._refresh_control()
        self._refresh_logs()

    def _refresh_sessions(self) -> None:
        current = self.active_session_id
        self.session_list.clear()
        for session in self.dashboard['sessions']:
            item = QListWidgetItem(f"{session['title']} ({len(session['messages'])})")
            item.setData(Qt.UserRole, session['id'])
            self.session_list.addItem(item)
        if self.session_list.count() == 0:
            return
        if not current:
            self.active_session_id = self.session_list.item(0).data(Qt.UserRole)
            self.session_list.setCurrentRow(0)
        else:
            for row in range(self.session_list.count()):
                if self.session_list.item(row).data(Qt.UserRole) == current:
                    self.session_list.setCurrentRow(row)
                    break
        self._render_chat_history()

    def _refresh_control(self) -> None:
        services = self.dashboard['services']
        lines = [f"{service['name']}: {service['status']}\n{service['detail']}" for service in services]
        self.service_text.setPlainText('\n\n'.join(lines))
        self.model_tree.clear()
        for model in self.dashboard['models']['items']:
            QTreeWidgetItem(self.model_tree, [model['id'], '当前' if model.get('active') else '可用'])
        self.plugin_tree.clear()
        for plugin in self.dashboard['plugins']:
            QTreeWidgetItem(self.plugin_tree, [plugin['id'], plugin['status']])

    def _refresh_logs(self) -> None:
        logs = self.api.get(f"/api/logs?{urlencode({'query': self.log_query.text()})}")
        self.log_view.setPlainText('\n'.join(f"[{item['level']}] [{item['service']}] {item['message']}" for item in logs))

    def _on_session_changed(self) -> None:
        item = self.session_list.currentItem()
        if item is None:
            return
        self.active_session_id = item.data(Qt.UserRole)
        self._render_chat_history()

    def _render_chat_history(self) -> None:
        session = next((item for item in self.dashboard['sessions'] if item['id'] == self.active_session_id), None)
        if not session:
            self.chat_view.clear()
            return
        lines = []
        for message in session['messages']:
            head = 'Agent' if message['role'] == 'assistant' else '你'
            lines.append(f"{head} [{message.get('agent') or '--'} / {message.get('model') or '--'}]\n{message['content']}\n")
        self.chat_view.setPlainText('\n'.join(lines))
        self.chat_view.moveCursor(QTextCursor.End)

    def _create_session(self) -> None:
        session = self.api.post('/api/sessions', {'title': 'Qt 会话'})
        self.active_session_id = session['id']
        self._refresh_all()

    def _send_message(self) -> None:
        text = self.input_box.toPlainText().strip()
        if not text:
            return
        if not self.active_session_id:
            self._create_session()
        self.input_box.clear()
        payload = self.api.post('/api/chat/start', {'session_id': self.active_session_id, 'message': text})
        self.stream_id = payload['stream_id']
        self.chat_view.appendPlainText('Agent [streaming]')
        self.stream_bridge = StreamBridge(self.api, self.stream_id)
        self.stream_bridge.chunk.connect(self.chat_view.insertPlainText)
        self.stream_bridge.failed.connect(lambda message: self.chat_view.appendPlainText(f"\n[错误] {message}"))
        self.stream_bridge.finished.connect(self._refresh_all)
        self.stream_thread = threading.Thread(target=self.stream_bridge.run, daemon=True)
        self.stream_thread.start()

    def _stop_stream(self) -> None:
        if not self.stream_id:
            return
        self.api.post('/api/chat/stop', {'stream_id': self.stream_id})
        if self.stream_bridge:
            self.stream_bridge.stop()
        self.stream_id = ''
        self._refresh_all()

    def _regenerate(self) -> None:
        if not self.active_session_id:
            return
        payload = self.api.post('/api/chat/regenerate', {'session_id': self.active_session_id})
        content = payload.get('content')
        if content:
            self.input_box.setPlainText(content)
            self._send_message()

    def _message_to_task(self) -> None:
        session = next((item for item in self.dashboard['sessions'] if item['id'] == self.active_session_id), None)
        if not session or not session['messages']:
            return
        message = session['messages'][-1]
        self.api.post('/api/tasks', {
            'title': message['content'][:28] or '来自聊天的任务',
            'description': message['content'],
            'priority': 'medium',
            'source': 'chat',
            'linked_session_id': session['id'],
            'linked_message_id': message['id'],
        })

    def _service_action(self, action: str) -> None:
        if action in {'stop', 'restart'}:
            if QMessageBox.question(self, '危险操作确认', f'将执行 {action} gateway，是否继续？') != QMessageBox.Yes:
                return
        self.api.post('/api/services/action', {'action': action})
        self._refresh_all()

    def _switch_model(self) -> None:
        current = self.model_tree.currentItem()
        if current is None:
            return
        self.api.post('/api/models/activate', {'model_id': current.text(0)})
        self._refresh_all()

    def _toggle_plugin(self, enabled: bool) -> None:
        current = self.plugin_tree.currentItem()
        if current is None:
            return
        if not enabled:
            if QMessageBox.question(self, '危险操作确认', f'停用插件 {current.text(0)}，是否继续？') != QMessageBox.Yes:
                return
        self.api.post('/api/plugins/action', {'plugin_id': current.text(0), 'enabled': enabled})
        self._refresh_all()


def run_qt_app(base_url: str) -> None:
    app = QApplication.instance() or QApplication(sys.argv)
    window = MainWindow(base_url)
    window.show()
    app.exec()
