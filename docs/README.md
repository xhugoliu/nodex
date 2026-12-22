# Docs

`docs/` 只保留长期有效且职责单一的技术与规划文档，不记录对话过程或执行日志。

## 按需文档路由

与根 [AGENTS.md](../AGENTS.md) 保持一致，按任务按需阅读：

| 任务类型 | 文档 | 说明 |
| --- | --- | --- |
| 项目入口与当前状态 | [README.md](../README.md) | 人类入口、快速开始与双语概览 |
| 仓库协作硬约束与验证命令 | [AGENTS.md](../AGENTS.md) | 架构红线、代码地图与回归门入口 |
| 产品定位与非目标 | [product.md](./product.md) | 项目主张、主路径与三大锁定技术栈边界 |
| CLI 与回归门用法 | [cli.md](./cli.md) | CLI 推荐流、AI 诊断/smoke/compare 与 `just default-path-gate` |
| Patch 规范 | [patch-model.md](./patch-model.md) | canonical patch v1 结构、支持操作与顺序校验规则 |
| 存储与工件布局 | [data-model.md](./data-model.md) | `.nodex/` 目录、SQLite schema v5、快照与 AI 工件 |
| 系统分层与 AI 运行时 | [architecture.md](./architecture.md) | Rust 内核、CLI、LangChain external runner 与 Tauri 边界 |
| 桌面端交互契约 | [desktop-v2.md](./desktop-v2.md) | 三栏 IA、右栏 `Context / Draft / Review` 与 handoff 语义 |
| 阶段演进与短期优先级 | [roadmap.md](./roadmap.md) | 已落地阶段、当前优先切口与暂缓项 |

## 更新规则

- 新事实推翻旧说法时直接替换，不叠矛盾补丁。
- 推荐路径只保留一个，过时入口与一次性试错过程及时清理。
- 命令细节优先收敛到 `--help`、脚本或 `justfile`；测试覆盖、状态字段只写摘要，细节以代码和测试为准。
- 涉及时效信息优先写明确路径、命令、schema version 与数据目录，少用相对时间词。
- 短期优先级统一维护在 [roadmap.md](./roadmap.md)，不重复回灌到其他文档。

## 提交约定

- 提交信息默认用简体中文，标题保持短、直、单一目的。
- 正文不是必填；需要写时，只保留 1–3 条对后续阅读真正有帮助的信息（例如行为变化、关键验证、未覆盖风险）。
- 不把提交信息写成日报、长篇复盘或固定评审模板；默认不展开 `Constraint`、`Rejected`、`Confidence`、`Directive` 这类段落。
- 若使用自动化提交技能，也以这里的项目风格为准，不盲目继承一次性异常历史样式。
