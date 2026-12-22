<a id="zh"></a>

# Nodex

<p align="center"><a href="#en">English</a></p>

> patch-first、local-first 的节点拓展工作台

Nodex 不是聊天驱动的画布工具。它当前的核心是：

- 共享 Rust CLI 内核
- 结构化 patch 编辑
- 本地工作区与 SQLite 存储
- source / evidence 最小链路
- external runner + LangChain 默认 AI 主路
- 一版过渡性 Tauri 桌面壳

## 快速开始

```bash
cargo run -- init
cargo run -- source import README.md --dry-run
cargo run -- source import README.md
cargo run -- node list
cargo run -- patch inspect examples/expand-root.json
cargo run -- patch apply examples/expand-root.json
cargo run -- snapshot save --label after-expand
cargo run -- export outline
```

## 当前状态

- CLI 内核已可用：`node` / `patch` / `source` / `snapshot` / `export`
- AI 主路已可用：OpenAI-compatible LangChain 作为当前默认推荐路径，继续复用 external runner、AI run 审计和 patch replay 边界
- 桌面端已可验证主路径，但仍是过渡性工作台，不是最终产品形态
- 当前短期重点是桌面默认界面的减法重构：
  中栏固定画布，右栏做节点作用域的 assistant workspace，调试 / 审计 / 对照细节留在 CLI 或次级入口

## 文档入口

- [文档索引](./docs/README.md)
- [产品定位](./docs/product.md)
- [CLI 使用说明](./docs/cli.md)
- [Patch 模型](./docs/patch-model.md)
- [数据模型](./docs/data-model.md)
- [架构说明](./docs/architecture.md)
- [短期执行清单](./docs/next-steps.md)
- [Desktop V2 蓝图](./docs/desktop-v2.md)
- [路线图](./docs/roadmap.md)

## Agent 指南

仓库级协作约束在 [AGENTS.md](./AGENTS.md)。

## 许可证

[MIT](./LICENSE)

---

<a id="en"></a>

# Nodex

<p align="center"><a href="#zh">简体中文</a></p>

> A patch-first, local-first workspace for node expansion

Nodex is not a chat-driven canvas tool. Its current core consists of:

- Shared Rust CLI core
- Structured patch editing
- Local workspace with SQLite storage
- Minimal source / evidence pipeline
- External runner + LangChain as the default AI path
- A transitional Tauri desktop shell

## Quickstart

```bash
cargo run -- init
cargo run -- source import README.md --dry-run
cargo run -- source import README.md
cargo run -- node list
cargo run -- patch inspect examples/expand-root.json
cargo run -- patch apply examples/expand-root.json
cargo run -- snapshot save --label after-expand
cargo run -- export outline
```

## Current Status

- CLI core is usable: `node` / `patch` / `source` / `snapshot` / `export`
- Main AI path is usable: OpenAI-compatible LangChain is the current recommended default path, continuing to reuse the external runner, AI run audit, and patch replay boundaries
- Desktop app can verify the main flow, though it remains a transitional workbench rather than the final product form
- Short-term focus is subtractive refactoring of the default desktop UI:
  a fixed canvas in the center pane, a node-scoped assistant workspace on the right pane, while keeping debugging, auditing, and diff details in the CLI or secondary views

## Documentation

- [Documentation Index](./docs/README.md)
- [Product Positioning](./docs/product.md)
- [CLI Guide](./docs/cli.md)
- [Patch Model](./docs/patch-model.md)
- [Data Model](./docs/data-model.md)
- [Architecture](./docs/architecture.md)
- [Short-Term Next Steps](./docs/next-steps.md)
- [Desktop V2 Blueprint](./docs/desktop-v2.md)
- [Roadmap](./docs/roadmap.md)

## Agent Guide

Repository-level collaboration invariants live in [AGENTS.md](./AGENTS.md).

## License

[MIT](./LICENSE)
