# 项目名称（待补充）

> 这是一个面向团队协作的最小项目骨架，适合从 0 到 1 启动开发。

## 1. 给新人的 30 秒理解

- 这个仓库目前是 **脚手架阶段**：先统一结构、流程和规范，再持续填充业务代码。
- 你可以先看：
  1. `README.md`（本文件）
  2. `docs/newcomer-checklist.md`（新人上手清单）
  3. `docs/architecture.md`（架构约定）
  4. `CONTRIBUTING.md`（提交与协作规则）

## 2. 目录结构

```text
.
├── README.md
├── CONTRIBUTING.md
├── Makefile
├── docs/
│   ├── architecture.md
│   └── newcomer-checklist.md
├── src/
├── tests/
└── scripts/
```

- `src/`: 业务代码（后续按模块拆分）
- `tests/`: 测试代码（与 `src/` 对应）
- `scripts/`: 团队脚本（构建、发布、数据处理等）
- `docs/`: 设计说明、流程规范、上手文档

## 3. 常用命令

```bash
make help
make check
```

> 当前是最小模板，后续可以把 lint/test/build 命令逐步接入到 `Makefile`。

## 4. 推荐开发流程

1. 从 `main`（或团队主分支）切分支开发。
2. 小步提交，保持每个 commit 单一目的。
3. 提交前至少运行一次 `make check`。
4. PR 描述清楚：**改了什么、为什么改、怎么验证**。

## 5. 下一步建议

- 明确技术栈（例如 Node/Python/Go）并补齐运行命令。
- 为 `src/` 增加第一个可运行样例。
- 接入 CI（至少跑格式检查和单元测试）。

