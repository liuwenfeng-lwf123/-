# OpenClaw Command Center

## 你本机马上执行的命令清单

### 1) 安装 Python 依赖

```bash
python3 --version
python3 -m pip install --upgrade pip
```

### 2) 安装 Qt / PySide6

```bash
python3 -m pip install -r requirements-qt.txt
```

### 3) 检查本机有没有 `openclaw`

```bash
which openclaw
openclaw --help
```

### 4) 检查本机有没有图形环境

Linux:

```bash
echo "$DISPLAY"
echo "$WAYLAND_DISPLAY"
```

macOS / Windows 只要能正常打开桌面应用即可。

### 5) 启动 Tkinter 临时版

```bash
./run-command-center.sh
```

### 6) 启动 Qt / PySide6 版

```bash
./run-qt-command-center.sh
```

### 7) 运行沙盒 / 当前环境验证报告

如果你只是先在当前环境跑一遍：

```bash
python3 tools/live_check.py \
  --message "请汇报当前 OpenClaw 运行状态。" \
  --stop-after 1.5 \
  --output reports/sandbox-validation-round1.json
```

### 8) 运行真实机器第一轮验证报告

只有在**真机已经装好 openclaw + 图形桌面 + PySide6** 后，才运行这个命令：

```bash
python3 tools/live_check.py \
  --message "请汇报当前 OpenClaw 运行状态。" \
  --stop-after 1.5 \
  --switch-model your-model-id \
  --toggle-plugin your-plugin-id \
  --restart-gateway \
  --log-query error \
  --output reports/real-machine-round1.json
```

## 报告文件保存在哪里

- 当前沙盒 / 当前环境验证：`reports/sandbox-validation-round1.json`
- 真实机器第一轮验证：`reports/real-machine-round1.json`

## 你先跑哪个版本

### 先跑顺序
1. 先跑 **Qt / PySide6 版**：`./run-qt-command-center.sh`
2. 如果 Qt 环境没装好，再临时跑 Tkinter 版：`./run-command-center.sh`
3. 确认窗口能打开后，再跑 `live_check.py`

## Qt / PySide6 当前启动方法

```bash
python3 -m openclaw_center.qt_launcher
```

或者：

```bash
./run-qt-command-center.sh
```

## Qt / PySide6 当前已经有的界面骨架

- 深色产品级窗口
- 左侧会话列表
- 中间聊天流
- 顶部模型 / Agent / 连接状态
- 底部输入区 + 发送 / 停止 / 重新生成
- 右侧服务 / 模型 / 插件 / 日志入口

## 危险操作确认

以下动作前保留确认：
- 重启 gateway
- 停止服务
- 停用插件
- 覆盖配置

## 你跑完后需要回传给我什么

请把下面这些直接回传给我：

1. `reports/real-machine-round1.json`
2. Qt 窗口启动截图
3. 聊天发送 + 流式返回截图
4. 停止生成截图
5. 模型切换前后截图
6. 插件 enable / disable 截图
7. gateway 重启或服务状态变化截图
8. 日志查询截图

## 什么情况下才能叫 `real-machine-round1`

只有真实机器上实际完成下面这些后，才算：
- 发送消息
- 流式返回
- 停止生成
- 切换模型
- 查看服务状态
- 重启 gateway
- 启用 / 停用插件
- 查看日志
