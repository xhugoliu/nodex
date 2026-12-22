# 架构说明

## 核心原则

- 先做稳定内核，再做交互壳
- 高层入口可以多样，低层执行统一收敛到 canonical patch（见 [patch-model.md](./patch-model.md)）
- 本地状态、来源与审计历史保留在 SQLite 与本地文件（见 [data-model.md](./data-model.md)）
- 默认桌面界面只服务节点工作流，调试 / 审计 / 对照留在 CLI、脚本层或次级入口（见 [desktop-v2.md](./desktop-v2.md)）

## 系统分层

### 1. 共享 Rust 内核（`src/`）

- `src/store.rs` 与 `src/store/{patching,queries,snapshots,source_import}.rs`：SQLite 工作区、查询、patching、snapshot、source import
- `src/patch.rs`：canonical patch 结构、顺序校验与预览
- `src/ai.rs`：AI request / response contract、external runner bridge、AI run 审计
- `src/project.rs` / `src/model.rs` / `src/source.rs`：工作区发现、路径布局、领域模型与 Markdown/TXT 切片

### 2. CLI（`src/main.rs`、`src/cli.rs`）

命令解析、可读文本 / 显式 JSON 输出分发与脚本调试入口；详见 [cli.md](./cli.md)。

### 3. 脚本层与 LangChain 默认 AI 主路（`scripts/`）

- 统一入口：`scripts/provider_runner.py`、`scripts/provider_doctor.py`、`scripts/provider_smoke.py`、`scripts/runner_compare.py`
- LangChain runner：`scripts/langchain_runner_common.py`、`scripts/langchain_openai_runner.py`、`scripts/langchain_anthropic_runner.py`

LangChain 是当前默认 AI runtime / orchestration 主路，落地于 external runner / scripts 层，**不直接进入 Rust core 或 SQLite schema**。它必须继续复用：

- `.nodex/ai/*.{request,response,meta}.json` 本地工件
- SQLite `ai_runs` 审计索引
- Rust 侧 patch validate / apply

当前脚本层职责划分：

- **OpenAI-compatible LangChain**（`langchain_openai_runner.py`）为默认推荐主路；**Anthropic-compatible**（`langchain_anthropic_runner.py`）保留为兼容与对照 lane，其 provider 特定质量约束隔离在各自 runner 文件中，不下沉到 Rust core。
- `langchain_runner_common.py` 收口 provider-agnostic 的输出处理：structured output normalize、plain JSON fallback、contract response completion、expand / explore patch normalization，以及 source-backed fallback scaffold（按 cited evidence 补最小 direct evidence 并标记 `runner_normalized:synthesized_direct_evidence_from_cited_evidence`）。
- fallback / normalization / retry / error 分类元数据同步进入 `ai_runs` 索引，并透传至 `ai show`、`ai compare`、`provider_smoke.py` 与 `runner_compare.py`（compare-only 离线回归用法见 [cli.md](./cli.md)）。

### 4. 桌面端（`desktop/`）

- `desktop/src-tauri/`：Tauri v2 命令桥与原生菜单，直接复用根 crate `nodex`
- `desktop/src/`：React + React Flow 过渡性交互壳，正按 [desktop-v2.md](./desktop-v2.md) 通过减法收口为极简节点工作流产品壳

## 硬边界与当前不做

- `Tauri` 是桌面壳，不替代共享内核；`React Flow` 只管画布呈现与视图状态，不持有 canonical workspace state
- 所有结构编辑必须回到 patch validate / apply，不允许桌面端直写状态
- 不把 provider SDK 塞进 Rust core，不把重型调试/运行细节面板或全局聊天窗口放回桌面主舞台
- 当前不展开通用 Intent Layer 大重构
