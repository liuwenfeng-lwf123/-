from __future__ import annotations

import json
import threading
import time
import tkinter as tk
from tkinter import messagebox, scrolledtext, ttk
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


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


class CommandCenterApp:
    def __init__(self, base_url: str) -> None:
        self.api = ApiClient(base_url)
        self.root = tk.Tk()
        self.root.title('OpenClaw Command Center')
        self.root.geometry('1540x980')
        self.root.configure(bg='#07111d')
        self.root.minsize(1320, 860)

        self.dashboard = {}
        self.active_session_id = ''
        self.active_stream_id = ''
        self.streaming = False
        self.stop_polling = False

        self._build_theme()
        self._build_layout()
        self._refresh_all()
        self._schedule_refresh()
        self.root.protocol('WM_DELETE_WINDOW', self._on_close)

    def run(self) -> None:
        self.root.mainloop()

    def _build_theme(self) -> None:
        style = ttk.Style(self.root)
        style.theme_use('clam')
        palette = {
            'bg': '#07111d',
            'panel': '#0e1828',
            'panel_2': '#111f33',
            'line': '#20324b',
            'text': '#eaf2ff',
            'muted': '#8fa4c0',
            'accent': '#71c7ff',
            'danger': '#ff8d86',
            'ok': '#69efbf',
        }
        self.colors = palette
        style.configure('.', background=palette['panel'], foreground=palette['text'], fieldbackground=palette['panel_2'])
        style.configure('TFrame', background=palette['panel'])
        style.configure('Card.TFrame', background=palette['panel_2'])
        style.configure('Header.TLabel', background=palette['bg'], foreground=palette['text'], font=('Helvetica', 22, 'bold'))
        style.configure('Muted.TLabel', background=palette['panel'], foreground=palette['muted'], font=('Helvetica', 10))
        style.configure('Title.TLabel', background=palette['panel'], foreground=palette['text'], font=('Helvetica', 14, 'bold'))
        style.configure('Nav.TButton', background=palette['panel_2'], foreground=palette['text'], borderwidth=0, padding=12)
        style.map('Nav.TButton', background=[('active', '#18304f')])
        style.configure('Accent.TButton', background=palette['accent'], foreground='#06111b', padding=10, font=('Helvetica', 10, 'bold'))
        style.map('Accent.TButton', background=[('active', '#8ad3ff')])
        style.configure('Danger.TButton', background='#3a1b20', foreground=palette['danger'], padding=10)
        style.map('Danger.TButton', background=[('active', '#55242b')])
        style.configure('Treeview', background=palette['panel_2'], fieldbackground=palette['panel_2'], foreground=palette['text'], bordercolor=palette['line'], rowheight=28)
        style.configure('Treeview.Heading', background='#13243b', foreground=palette['text'], relief='flat')
        style.map('Treeview.Heading', background=[('active', '#173052')])
        style.configure('TNotebook', background=palette['bg'], borderwidth=0)
        style.configure('TNotebook.Tab', background='#102036', foreground=palette['muted'], padding=(16, 10))
        style.map('TNotebook.Tab', background=[('selected', palette['panel'])], foreground=[('selected', palette['text'])])

    def _build_layout(self) -> None:
        self.root.grid_columnconfigure(1, weight=1)
        self.root.grid_rowconfigure(0, weight=1)

        sidebar = tk.Frame(self.root, bg='#0b1422', width=240, highlightthickness=1, highlightbackground='#20324b')
        sidebar.grid(row=0, column=0, sticky='nsew')
        sidebar.grid_propagate(False)
        main = tk.Frame(self.root, bg=self.colors['bg'])
        main.grid(row=0, column=1, sticky='nsew', padx=18, pady=18)
        main.grid_columnconfigure(0, weight=1)
        main.grid_rowconfigure(1, weight=1)

        tk.Label(sidebar, text='OpenClaw', bg='#0b1422', fg='white', font=('Helvetica', 24, 'bold')).pack(anchor='w', padx=20, pady=(24, 0))
        tk.Label(sidebar, text='Command Center', bg='#0b1422', fg='#8fa4c0', font=('Helvetica', 12)).pack(anchor='w', padx=20, pady=(0, 20))

        for key, label in [('dashboard', '指挥总览'), ('chat', '对话中枢'), ('control', '服务控制'), ('logs', '日志读取'), ('tasks', '任务调度'), ('settings', '配置管理')]:
            ttk.Button(sidebar, text=label, style='Nav.TButton', command=lambda current=key: self.notebook.select(self.tabs[current])).pack(fill='x', padx=14, pady=6)

        self.sidebar_meta = tk.Label(sidebar, text='等待连接 OpenClaw…', justify='left', bg='#0b1422', fg='#8fa4c0', font=('Helvetica', 11))
        self.sidebar_meta.pack(side='bottom', anchor='w', padx=20, pady=20)

        header = tk.Frame(main, bg=self.colors['bg'])
        header.grid(row=0, column=0, sticky='ew')
        header.grid_columnconfigure(0, weight=1)
        ttk.Label(header, text='真正能管理，也真正能对话', style='Header.TLabel').grid(row=0, column=0, sticky='w')
        self.status_chip = tk.Label(header, text='本地后端启动中', bg='#14253d', fg='#71c7ff', padx=14, pady=8)
        self.status_chip.grid(row=0, column=1, sticky='e')
        tk.Label(header, text='同一桌面里完成 OpenClaw 的聊天、配置、模型、插件、服务、日志与任务控制。', bg=self.colors['bg'], fg='#8fa4c0', font=('Helvetica', 11)).grid(row=1, column=0, sticky='w', pady=(8, 16), columnspan=2)

        self.notebook = ttk.Notebook(main)
        self.notebook.grid(row=1, column=0, sticky='nsew')
        self.tabs = {}

        self.tabs['dashboard'] = self._build_dashboard_tab()
        self.tabs['chat'] = self._build_chat_tab()
        self.tabs['control'] = self._build_control_tab()
        self.tabs['logs'] = self._build_logs_tab()
        self.tabs['tasks'] = self._build_tasks_tab()
        self.tabs['settings'] = self._build_settings_tab()

    def _new_tab(self, title: str) -> tk.Frame:
        frame = tk.Frame(self.notebook, bg=self.colors['panel'])
        self.notebook.add(frame, text=title)
        return frame

    def _build_dashboard_tab(self) -> tk.Frame:
        frame = self._new_tab('指挥总览')
        top = tk.Frame(frame, bg=self.colors['panel'])
        top.pack(fill='x', padx=18, pady=18)
        self.summary_cards = {}
        for idx, key in enumerate(['连接模式', '服务状态', '当前模型', '当前 Agent', '任务队列', 'CPU', '内存', '日志数']):
            card = tk.Frame(top, bg=self.colors['panel_2'], highlightthickness=1, highlightbackground=self.colors['line'])
            card.grid(row=idx // 4, column=idx % 4, sticky='nsew', padx=8, pady=8)
            top.grid_columnconfigure(idx % 4, weight=1)
            tk.Label(card, text=key, bg=self.colors['panel_2'], fg=self.colors['muted']).pack(anchor='w', padx=16, pady=(14, 4))
            value = tk.Label(card, text='--', bg=self.colors['panel_2'], fg=self.colors['text'], font=('Helvetica', 20, 'bold'))
            value.pack(anchor='w', padx=16, pady=(0, 14))
            self.summary_cards[key] = value
        self.status_text = scrolledtext.ScrolledText(frame, height=18, bg='#0b1422', fg=self.colors['text'], insertbackground='white', relief='flat')
        self.status_text.pack(fill='both', expand=True, padx=18, pady=(0, 18))
        return frame

    def _build_chat_tab(self) -> tk.Frame:
        frame = self._new_tab('对话中枢')
        frame.grid_columnconfigure(1, weight=1)
        frame.grid_rowconfigure(0, weight=1)
        left = tk.Frame(frame, bg=self.colors['panel'])
        left.grid(row=0, column=0, sticky='nsw', padx=(18, 10), pady=18)
        right = tk.Frame(frame, bg=self.colors['panel'])
        right.grid(row=0, column=1, sticky='nsew', padx=(10, 18), pady=18)
        right.grid_rowconfigure(1, weight=1)
        right.grid_columnconfigure(0, weight=1)

        header = tk.Frame(left, bg=self.colors['panel'])
        header.pack(fill='x')
        tk.Label(header, text='多会话', bg=self.colors['panel'], fg=self.colors['text'], font=('Helvetica', 14, 'bold')).pack(side='left')
        ttk.Button(header, text='新建会话', style='Accent.TButton', command=self._create_session).pack(side='right')
        self.sessions_list = tk.Listbox(left, bg='#0b1422', fg=self.colors['text'], highlightthickness=1, highlightbackground=self.colors['line'], selectbackground='#19334f', width=28)
        self.sessions_list.pack(fill='both', expand=True, pady=(12, 0))
        self.sessions_list.bind('<<ListboxSelect>>', lambda _event: self._on_select_session())

        chat_header = tk.Frame(right, bg=self.colors['panel'])
        chat_header.grid(row=0, column=0, sticky='ew')
        tk.Label(chat_header, text='聊天会话层', bg=self.colors['panel'], fg=self.colors['text'], font=('Helvetica', 14, 'bold')).pack(side='left')
        ttk.Button(chat_header, text='重新生成', style='Nav.TButton', command=self._regenerate).pack(side='right', padx=(8, 0))
        ttk.Button(chat_header, text='停止生成', style='Danger.TButton', command=self._stop_stream).pack(side='right')
        self.chat_history = scrolledtext.ScrolledText(right, bg='#0b1422', fg=self.colors['text'], insertbackground='white', relief='flat', wrap='word')
        self.chat_history.grid(row=1, column=0, sticky='nsew', pady=12)
        self.chat_history.configure(state='disabled')
        composer = tk.Frame(right, bg=self.colors['panel'])
        composer.grid(row=2, column=0, sticky='ew')
        composer.grid_columnconfigure(0, weight=1)
        self.chat_input = scrolledtext.ScrolledText(composer, height=6, bg='#122038', fg=self.colors['text'], insertbackground='white', relief='flat', wrap='word')
        self.chat_input.grid(row=0, column=0, sticky='ew')
        actions = tk.Frame(composer, bg=self.colors['panel'])
        actions.grid(row=0, column=1, sticky='ns', padx=(12, 0))
        ttk.Button(actions, text='发送消息', style='Accent.TButton', command=self._send_message).pack(fill='x')
        ttk.Button(actions, text='转为任务', style='Nav.TButton', command=self._message_to_task).pack(fill='x', pady=(8, 0))
        return frame

    def _build_control_tab(self) -> tk.Frame:
        frame = self._new_tab('服务控制')
        frame.grid_columnconfigure(0, weight=1)
        frame.grid_columnconfigure(1, weight=1)
        frame.grid_rowconfigure(0, weight=1)
        left = tk.Frame(frame, bg=self.colors['panel'])
        right = tk.Frame(frame, bg=self.colors['panel'])
        left.grid(row=0, column=0, sticky='nsew', padx=(18, 10), pady=18)
        right.grid(row=0, column=1, sticky='nsew', padx=(10, 18), pady=18)
        tk.Label(left, text='服务与模型', bg=self.colors['panel'], fg=self.colors['text'], font=('Helvetica', 14, 'bold')).pack(anchor='w')
        self.control_text = scrolledtext.ScrolledText(left, bg='#0b1422', fg=self.colors['text'], relief='flat', height=20)
        self.control_text.pack(fill='both', expand=True, pady=12)
        buttons = tk.Frame(left, bg=self.colors['panel'])
        buttons.pack(fill='x')
        for action in [('启动', 'start'), ('停止', 'stop'), ('重启', 'restart')]:
            ttk.Button(buttons, text=action[0], style='Nav.TButton', command=lambda current=action[1]: self._service_action(current)).pack(side='left', padx=(0, 8))
        ttk.Button(buttons, text='重载配置', style='Danger.TButton', command=self._restart_after_confirm).pack(side='left')

        tk.Label(right, text='模型 / 插件状态', bg=self.colors['panel'], fg=self.colors['text'], font=('Helvetica', 14, 'bold')).pack(anchor='w')
        self.model_tree = ttk.Treeview(right, columns=('id', 'state'), show='headings', height=6)
        self.model_tree.heading('id', text='模型')
        self.model_tree.heading('state', text='状态')
        self.model_tree.pack(fill='x', pady=(12, 10))
        model_actions = tk.Frame(right, bg=self.colors['panel'])
        model_actions.pack(fill='x')
        ttk.Button(model_actions, text='切换选中模型', style='Accent.TButton', command=self._switch_selected_model).pack(side='left')
        self.plugin_tree = ttk.Treeview(right, columns=('id', 'state'), show='headings', height=10)
        self.plugin_tree.heading('id', text='插件')
        self.plugin_tree.heading('state', text='状态')
        self.plugin_tree.pack(fill='both', expand=True, pady=(12, 10))
        plugin_actions = tk.Frame(right, bg=self.colors['panel'])
        plugin_actions.pack(fill='x')
        ttk.Button(plugin_actions, text='启用插件', style='Nav.TButton', command=lambda: self._toggle_plugin(True)).pack(side='left', padx=(0, 8))
        ttk.Button(plugin_actions, text='停用插件', style='Danger.TButton', command=lambda: self._toggle_plugin(False)).pack(side='left')
        return frame

    def _build_logs_tab(self) -> tk.Frame:
        frame = self._new_tab('日志读取')
        frame.grid_columnconfigure(0, weight=1)
        frame.grid_rowconfigure(1, weight=1)
        bar = tk.Frame(frame, bg=self.colors['panel'])
        bar.grid(row=0, column=0, sticky='ew', padx=18, pady=(18, 8))
        tk.Label(bar, text='日志读取层', bg=self.colors['panel'], fg=self.colors['text'], font=('Helvetica', 14, 'bold')).pack(side='left')
        self.log_query = tk.StringVar()
        entry = tk.Entry(bar, textvariable=self.log_query, bg='#122038', fg=self.colors['text'], insertbackground='white', relief='flat', width=32)
        entry.pack(side='right')
        ttk.Button(bar, text='搜索日志', style='Accent.TButton', command=self._refresh_logs).pack(side='right', padx=(0, 8))
        self.logs_text = scrolledtext.ScrolledText(frame, bg='#0b1422', fg=self.colors['text'], relief='flat')
        self.logs_text.grid(row=1, column=0, sticky='nsew', padx=18, pady=(0, 18))
        return frame

    def _build_tasks_tab(self) -> tk.Frame:
        frame = self._new_tab('任务调度')
        frame.grid_columnconfigure(0, weight=1)
        frame.grid_columnconfigure(1, weight=1)
        left = tk.Frame(frame, bg=self.colors['panel'])
        right = tk.Frame(frame, bg=self.colors['panel'])
        left.grid(row=0, column=0, sticky='nsew', padx=(18, 10), pady=18)
        right.grid(row=0, column=1, sticky='nsew', padx=(10, 18), pady=18)
        tk.Label(left, text='任务队列', bg=self.colors['panel'], fg=self.colors['text'], font=('Helvetica', 14, 'bold')).pack(anchor='w')
        self.task_tree = ttk.Treeview(left, columns=('title', 'status', 'priority'), show='headings', height=18)
        for key, label in [('title', '任务'), ('status', '状态'), ('priority', '优先级')]:
            self.task_tree.heading(key, text=label)
        self.task_tree.pack(fill='both', expand=True, pady=(12, 0))
        tk.Label(right, text='创建任务', bg=self.colors['panel'], fg=self.colors['text'], font=('Helvetica', 14, 'bold')).pack(anchor='w')
        self.task_title = tk.Entry(right, bg='#122038', fg=self.colors['text'], insertbackground='white', relief='flat')
        self.task_title.pack(fill='x', pady=(12, 8))
        self.task_desc = scrolledtext.ScrolledText(right, height=10, bg='#122038', fg=self.colors['text'], insertbackground='white', relief='flat')
        self.task_desc.pack(fill='both', expand=True)
        self.task_priority = tk.StringVar(value='medium')
        ttk.Combobox(right, textvariable=self.task_priority, values=['low', 'medium', 'high'], state='readonly').pack(fill='x', pady=8)
        ttk.Button(right, text='加入队列', style='Accent.TButton', command=self._create_task).pack(anchor='e')
        return frame

    def _build_settings_tab(self) -> tk.Frame:
        frame = self._new_tab('配置管理')
        frame.grid_columnconfigure(0, weight=1)
        frame.grid_rowconfigure(1, weight=1)
        bar = tk.Frame(frame, bg=self.colors['panel'])
        bar.grid(row=0, column=0, sticky='ew', padx=18, pady=(18, 8))
        tk.Label(bar, text='配置管理层', bg=self.colors['panel'], fg=self.colors['text'], font=('Helvetica', 14, 'bold')).pack(side='left')
        ttk.Button(bar, text='保存覆盖', style='Danger.TButton', command=self._save_config).pack(side='right')
        self.config_text = scrolledtext.ScrolledText(frame, bg='#0b1422', fg=self.colors['text'], insertbackground='white', relief='flat')
        self.config_text.grid(row=1, column=0, sticky='nsew', padx=18, pady=(0, 18))
        return frame

    def _schedule_refresh(self) -> None:
        self.root.after(5000, self._periodic_refresh)

    def _periodic_refresh(self) -> None:
        if self.stop_polling:
            return
        self._refresh_all()
        self._schedule_refresh()

    def _request_dashboard(self):
        return self.api.get('/api/dashboard')

    def _refresh_all(self) -> None:
        try:
            self.dashboard = self._request_dashboard()
        except URLError as exc:
            self.status_chip.configure(text=f'后端不可用: {exc.reason}', bg='#3a1b20', fg=self.colors['danger'])
            return
        bridge_ok = self.dashboard['bridge']['available']
        gateway_running = self.dashboard['gateway'].get('status') == 'running'
        self.status_chip.configure(
            text='OpenClaw 已连接' if bridge_ok else '未检测到 openclaw',
            bg='#123126' if bridge_ok else '#3a1b20',
            fg=self.colors['ok'] if bridge_ok else self.colors['danger'],
        )
        self.sidebar_meta.configure(text=f"CLI: {'在线' if bridge_ok else '缺失'}\nGateway: {'运行中' if gateway_running else '未运行'}\nModel: {self.dashboard['currentModel']}\nAgent: {self.dashboard['currentAgent']}")
        self._refresh_dashboard_tab()
        self._refresh_sessions()
        self._refresh_control_tab()
        self._refresh_logs()
        self._refresh_tasks()
        self._refresh_settings()

    def _refresh_dashboard_tab(self) -> None:
        services = self.dashboard['services']
        resource = self.dashboard['resource']
        self.summary_cards['连接模式'].configure(text='真实 OpenClaw' if self.dashboard['bridge']['available'] else '本地兜底')
        self.summary_cards['服务状态'].configure(text=' / '.join(item['status'] for item in services))
        self.summary_cards['当前模型'].configure(text=self.dashboard['currentModel'])
        self.summary_cards['当前 Agent'].configure(text=self.dashboard['currentAgent'])
        self.summary_cards['任务队列'].configure(text=str(resource['queueDepth']))
        self.summary_cards['CPU'].configure(text=f"{resource['cpuLoadPercent']}%")
        self.summary_cards['内存'].configure(text=f"{resource['memoryUsedMb']} / {resource['memoryTotalMb']} MB")
        self.summary_cards['日志数'].configure(text=str(resource['logEntries']))
        self.status_text.delete('1.0', tk.END)
        self.status_text.insert(tk.END, '=== OpenClaw 总状态 ===\n')
        for line in self.dashboard['overallStatus'].get('lines') or [self.dashboard['overallStatus'].get('text', '')]:
            self.status_text.insert(tk.END, f'{line}\n')
        self.status_text.insert(tk.END, '\n=== 服务 ===\n')
        for service in services:
            self.status_text.insert(tk.END, f"- {service['name']}: {service['status']}\n  {service['detail']}\n")
        self.status_text.insert(tk.END, f"\n=== 运行环境 ===\n{resource['platform']}\n")

    def _refresh_sessions(self) -> None:
        sessions = self.dashboard['sessions']
        titles = [f"{session['title']} ({len(session['messages'])})" for session in sessions]
        current_selection = self.sessions_list.curselection()
        current_index = current_selection[0] if current_selection else 0
        self.sessions_list.delete(0, tk.END)
        for title in titles:
            self.sessions_list.insert(tk.END, title)
        if sessions:
            if not self.active_session_id:
                self.active_session_id = sessions[0]['id']
                current_index = 0
            else:
                for idx, session in enumerate(sessions):
                    if session['id'] == self.active_session_id:
                        current_index = idx
                        break
            self.sessions_list.selection_set(current_index)
            self.sessions_list.activate(current_index)
            self._render_chat_history()

    def _refresh_control_tab(self) -> None:
        self.control_text.delete('1.0', tk.END)
        self.control_text.insert(tk.END, f"OpenClaw CLI: {self.dashboard['bridge']['binary'] or '未找到'}\n")
        self.control_text.insert(tk.END, f"Gateway status: {self.dashboard['gateway'].get('status')}\n\n")
        self.control_text.insert(tk.END, f"{self.dashboard['gateway'].get('detail', '')}\n")
        for item in self.model_tree.get_children():
            self.model_tree.delete(item)
        for model in self.dashboard['models']['items']:
            self.model_tree.insert('', tk.END, values=(model['id'], '当前' if model.get('active') else '可用'))
        for item in self.plugin_tree.get_children():
            self.plugin_tree.delete(item)
        for plugin in self.dashboard['plugins']:
            self.plugin_tree.insert('', tk.END, values=(plugin['id'], plugin['status']))

    def _refresh_logs(self) -> None:
        logs = self.api.get(f"/api/logs?{urlencode({'query': self.log_query.get()})}")
        self.logs_text.delete('1.0', tk.END)
        for entry in logs:
            stamp = entry['timestamp'] or '--'
            self.logs_text.insert(tk.END, f"[{stamp}] [{entry['level'].upper()}] [{entry['service']}] {entry['message']}\n")

    def _refresh_tasks(self) -> None:
        for item in self.task_tree.get_children():
            self.task_tree.delete(item)
        for task in self.dashboard['tasks']:
            self.task_tree.insert('', tk.END, values=(task['title'], task['status'], task['priority']))

    def _refresh_settings(self) -> None:
        if self.notebook.index(self.notebook.select()) == self.notebook.index(self.tabs['settings']) and self.config_text.edit_modified():
            return
        self.config_text.delete('1.0', tk.END)
        self.config_text.insert(tk.END, self.dashboard['configRaw'])
        self.config_text.edit_modified(False)

    def _on_select_session(self) -> None:
        selection = self.sessions_list.curselection()
        if not selection:
            return
        idx = selection[0]
        sessions = self.dashboard['sessions']
        if idx >= len(sessions):
            return
        self.active_session_id = sessions[idx]['id']
        self._render_chat_history()

    def _render_chat_history(self) -> None:
        sessions = self.dashboard['sessions']
        session = next((item for item in sessions if item['id'] == self.active_session_id), None)
        self.chat_history.configure(state='normal')
        self.chat_history.delete('1.0', tk.END)
        if not session:
            self.chat_history.configure(state='disabled')
            return
        for message in session['messages']:
            head = 'Agent' if message['role'] == 'assistant' else '你'
            suffix = f"[{message.get('agent') or '--'} / {message.get('model') or '--'}]"
            self.chat_history.insert(tk.END, f"{head} {suffix}\n", 'head')
            self.chat_history.insert(tk.END, f"{message['content']}\n\n")
        self.chat_history.configure(state='disabled')
        self.chat_history.see(tk.END)

    def _create_session(self) -> None:
        session = self.api.post('/api/sessions', {'title': '新指挥会话'})
        self.active_session_id = session['id']
        self._refresh_all()
        self.notebook.select(self.tabs['chat'])

    def _send_message(self) -> None:
        if self.streaming:
            return
        if not self.active_session_id:
            self._create_session()
        message = self.chat_input.get('1.0', tk.END).strip()
        if not message:
            return
        self.chat_input.delete('1.0', tk.END)
        self.streaming = True
        reply = self.api.post('/api/chat/start', {'session_id': self.active_session_id, 'message': message})
        self.active_stream_id = reply['stream_id']
        self._append_streaming_header()
        threading.Thread(target=self._poll_stream_loop, daemon=True).start()

    def _append_streaming_header(self) -> None:
        self.chat_history.configure(state='normal')
        self.chat_history.insert(tk.END, 'Agent [streaming]\n')
        self.chat_history.configure(state='disabled')

    def _poll_stream_loop(self) -> None:
        while self.streaming and self.active_stream_id:
            payload = self.api.get(f'/api/chat/streams/{self.active_stream_id}')
            events = payload.get('events', [])
            for event in events:
                self.root.after(0, self._apply_stream_event, event)
            if payload.get('done'):
                self.streaming = False
                self.active_stream_id = ''
                self.root.after(0, self._refresh_all)
                return
            time.sleep(0.25)

    def _apply_stream_event(self, event: dict) -> None:
        self.chat_history.configure(state='normal')
        if event['type'] == 'chunk':
            self.chat_history.insert(tk.END, event.get('data', ''))
        elif event['type'] == 'error':
            self.chat_history.insert(tk.END, f"\n[错误] {event.get('data', '')}\n")
        elif event['type'] == 'done':
            self.chat_history.insert(tk.END, '\n\n')
        self.chat_history.configure(state='disabled')
        self.chat_history.see(tk.END)

    def _stop_stream(self) -> None:
        if not self.active_stream_id:
            return
        self.api.post('/api/chat/stop', {'stream_id': self.active_stream_id})
        self.streaming = False
        self.active_stream_id = ''
        self._refresh_all()

    def _regenerate(self) -> None:
        if not self.active_session_id:
            return
        payload = self.api.post('/api/chat/regenerate', {'session_id': self.active_session_id})
        content = payload.get('content')
        if content:
            self.chat_input.delete('1.0', tk.END)
            self.chat_input.insert(tk.END, content)
            self._send_message()

    def _message_to_task(self) -> None:
        session = next((item for item in self.dashboard['sessions'] if item['id'] == self.active_session_id), None)
        if not session or not session['messages']:
            return
        message = session['messages'][-1]
        self.api.post('/api/tasks', {
            'title': (message['content'][:28] or '来自聊天的任务'),
            'description': message['content'],
            'priority': 'medium',
            'source': 'chat',
            'linked_session_id': session['id'],
            'linked_message_id': message['id'],
        })
        self._refresh_all()
        self.notebook.select(self.tabs['tasks'])

    def _service_action(self, action: str) -> None:
        if action in {'stop', 'restart'} and not messagebox.askyesno('危险操作确认', f'将对 OpenClaw Gateway 执行 {action}，是否继续？'):
            return
        result = self.api.post('/api/services/action', {'action': action})
        if not result['ok']:
            messagebox.showerror('操作失败', result['stderr'] or result['stdout'])
        self._refresh_all()

    def _restart_after_confirm(self) -> None:
        if not messagebox.askyesno('危险操作确认', '这会覆盖配置后重启关键服务，是否继续？'):
            return
        self._service_action('restart')

    def _switch_selected_model(self) -> None:
        selected = self.model_tree.selection()
        if not selected:
            return
        model_id = self.model_tree.item(selected[0])['values'][0]
        result = self.api.post('/api/models/activate', {'model_id': model_id})
        if not result['ok']:
            messagebox.showerror('切换失败', result['stderr'] or result['stdout'])
            return
        self._refresh_all()

    def _toggle_plugin(self, enabled: bool) -> None:
        selected = self.plugin_tree.selection()
        if not selected:
            return
        plugin_id = self.plugin_tree.item(selected[0])['values'][0]
        if not enabled and not messagebox.askyesno('危险操作确认', f'停用插件 {plugin_id} 可能影响 OpenClaw 运行，是否继续？'):
            return
        result = self.api.post('/api/plugins/action', {'plugin_id': plugin_id, 'enabled': enabled})
        if not result['ok']:
            messagebox.showerror('插件操作失败', result['stderr'] or result['stdout'])
        self._refresh_all()

    def _create_task(self) -> None:
        title = self.task_title.get().strip()
        desc = self.task_desc.get('1.0', tk.END).strip()
        if not title or not desc:
            return
        self.api.post('/api/tasks', {'title': title, 'description': desc, 'priority': self.task_priority.get(), 'source': 'manual'})
        self.task_title.delete(0, tk.END)
        self.task_desc.delete('1.0', tk.END)
        self._refresh_all()

    def _save_config(self) -> None:
        if not messagebox.askyesno('危险操作确认', '这将覆盖 OpenClaw 配置文件，是否确认保存？'):
            return
        result = self.api.post('/api/config/save', {'text': self.config_text.get('1.0', tk.END)})
        self.config_text.edit_modified(False)
        if result.get('saved'):
            messagebox.showinfo('保存成功', f"已写入 {result['path']}\n建议随后执行一次 Gateway 重启。")
        self._refresh_all()

    def _on_close(self) -> None:
        self.stop_polling = True
        try:
            if self.active_stream_id:
                self.api.post('/api/chat/stop', {'stream_id': self.active_stream_id})
        except Exception:  # noqa: BLE001
            pass
        self.root.destroy()
