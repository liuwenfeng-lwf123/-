# Validation Status

## 代码层已接好

- 真实 `openclaw agent` 消息发送与 stdout 流式读取
- 停止生成（终止 agent 子进程）
- `openclaw gateway status/start/stop/restart`
- `openclaw models list` + 模型切换
- `openclaw plugins list/enable/disable`
- `openclaw logs --json|--limit`
- 真实配置文件读取与覆盖保存
- 本地后端 API、桌面 UI、多会话、本地任务队列

## 在当前沙盒里真实跑到的结果（输出到 `reports/sandbox-validation-round1.json`）

- 本地后端可启动
- 桌面打包脚本可产出 `.pyz`
- 桌面入口安装脚本可生成 `.desktop`
- `tools/live_check.py` 可执行并输出真实联调结果
- 当前联调结果为：
  - `openclaw` 二进制不存在
  - Gateway 状态为 `stopped`
  - 聊天流真实返回的是 CLI 缺失错误
  - 日志搜索结果为空

## 还缺真实 OpenClaw 环境验证的成功项

以下能力已经写好接口，但需要在**安装了 openclaw 且有图形环境**的真实机器上跑出“成功结果”：

- 成功发送一条真实消息并收到正常回答
- 成功看到流式返回文本
- 成功点击停止生成并中断长回复
- 成功切换模型
- 成功读取真实日志
- 成功启用或停用真实插件
- 成功重启 Gateway
- 成功看到服务状态为运行中

## 当前仍受沙盒限制的部分

- 没有 `openclaw` 二进制，无法完成成功的 OpenClaw 联调
- 没有 `DISPLAY` / `WAYLAND_DISPLAY`，无法实际拉起桌面窗口
- 没有截图工具，无法产出 GUI 截图
- 没有 Qt / PySide6 依赖，当前无法在此沙盒内完成 Qt 路线升级验证
