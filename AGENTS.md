# Nodex - Agent Guide

Nodex 是**脑图优先、节点拓展优先、patch-first、local-first、历史可恢复**的本地工作台（不是聊天驱动 UI）。代码与测试是事实源，本文件为项目级硬约束。

## 1. 架构与技术栈硬红线

1. **Patch-first**：所有结构编辑必须收敛到 canonical patch（`version: 1`）的 validate / apply；CLI 便捷命令与 AI 输出均复用 patch 引擎，禁止新增绕过 patch 的直写路径。
2. **Local-first 与历史不可静默破坏**：工作区位于 `./.nodex/`（`project.db` schema v5 及 `runs/` `snapshots/` `sources/` `exports/` `ai/`）。核心工作流不依赖云端；不得删除 patch/snapshot 归档逻辑，恢复快照前必须继续保存 `auto-before-restore-*` 安全快照。
3. **内核先于壳**：核心能力沉在共享 Rust 内核（`src/`）。`Tauri` 与 `React Flow` 仅作外壳与视图层，不持有 canonical state；重做桌面交互时不得绕开 `patch / store / ai` 内核。
4. **三条锁定技术栈（不得擅自替换）**：`Tauri`（桌面壳）、`LangChain`（默认 AI 编排主路，现落于 `scripts/` external runner 层，不把 provider SDK 塞进 Rust core）、`SQLite`（本地存储）。确需触碰前须先暂停并同步文档。
5. **桌面默认做减法**：主舞台仅保留左栏轻导航、中栏画布、右栏节点作用域 assistant workspace（`Context / Draft / Review`），只服务 `选中节点 -> 看懂上下文 -> 起草 -> review -> apply`。非核心 surface 优先删除、合并或降级；run id、artifact、compare、raw payload、history、recovery、provider diagnostics 留在 CLI、脚本层或次级入口。

## 2. 按需文档路由

动手前仅读取与当前任务相关的文档（与 [docs/README.md](./docs/README.md) 保持一致）：

| 任务类型 | 必读文档 |
| --- | --- |
| 产品定位、主路径主张与非目标 | [docs/product.md](./docs/product.md) |
| CLI 命令、AI 诊断、smoke、compare 与回归门 | [docs/cli.md](./docs/cli.md) |
| Canonical patch 结构、支持操作与顺序校验规则 | [docs/patch-model.md](./docs/patch-model.md) |
| `.nodex/` 布局、SQLite schema v5、快照与 AI 工件 | [docs/data-model.md](./docs/data-model.md) |
| 分层边界与 LangChain external runner 契约 | [docs/architecture.md](./docs/architecture.md) |
| 桌面三栏 IA、右栏语义、handoff / focus 约束 | [docs/desktop-v2.md](./docs/desktop-v2.md) |
| 长期阶段、短期优先级与暂缓项 | [docs/roadmap.md](./docs/roadmap.md) |

## 3. 代码地图

```text
src/                              # 共享 Rust 内核与 CLI（Cargo edition 2024）
├── main.rs / cli.rs / lib.rs     # CLI 入口、子命令（init/ai/node/patch/source/snapshot/export）
├── model.rs / project.rs         # 核心领域类型、工作区向上发现与 .nodex/ 布局
├── patch.rs / source.rs          # Canonical patch 预览校验、Markdown/TXT 来源切片
├── ai.rs                         # AI request/response 契约、external runner 桥与运行审计
└── store.rs + store/             # SQLite 主库（patching / queries / snapshots / source_import）
desktop/
├── src-tauri/src/lib.rs          # Tauri v2 命令桥与原生菜单（直接依赖根 crate `nodex`）
└── src/                          # React + React Flow 过渡壳、app-helpers.ts、components/、*.test.ts(x)
scripts/                          # Python AI/provider 工具链与 smoke/compare 回归
├── provider_{registry,runtime,doctor,runner,smoke}.py
├── langchain_{runner_common,openai_runner,anthropic_runner}.py
├── desktop_flow_smoke.py / runner_compare.py / compare_offline_runner.py
├── fixtures/*.md                 # 回归测试夹具（非文档，切勿当文档修改）
└── tests/                        # unittest 套件（test_provider_{contexts,registry,tools}.py）
examples/expand-root.json         # 示例 patch
justfile                          # 常用命令与统一回归门入口
```

## 4. 验证与回归命令

```bash
# 默认路径统一回归门（按固定 5 步执行；无 just 时可手动逐条运行）
just default-path-gate
# 等价于：
#   cargo fmt --check
#   cargo test
#   cd desktop && npm run test:logic
#   python3 scripts/desktop_flow_smoke.py --json
#   python3 scripts/provider_smoke.py --provider openai --scenario source-root --json

# 常用局部检查
cargo fmt && cargo test                               # Rust 内核改动必跑
cd desktop && npm run check:all                       # 桌面开发超集（tsc + test:logic + check:tauri + test:core）
python3 -m unittest discover -s scripts/tests         # Python 脚本层单测
just provider-doctor                                  # 检查 provider / .env.local 配置
```

## 5. 实现约定与文档同步

- **小步克制**：做小而完整的改动，不把未实现能力写成已完成，不为“顺手整理”大面积重写无关代码。
- **Rust / CLI**：保持简单直接，避免过早抽象；错误统一 `anyhow` 附节点/patch/约束上下文；默认可读输出，机读模式用显式 `--format json`；新命令优先归入 `node / patch / source / snapshot / export / ai`。
- **文档同步触发器**：改 CLI → `docs/cli.md`；改 patch → `docs/patch-model.md`；改目录/schema/快照 → `docs/data-model.md`；改架构或 LangChain 边界 → `docs/architecture.md`；改桌面交互/handoff → `docs/desktop-v2.md`；改优先级 → `docs/roadmap.md`；触碰 `Tauri`/`LangChain`/`SQLite` 角色 → 同步 `README.md`、`docs/{product,architecture,roadmap}.md` 与本文件。新事实直接替换旧说法，不叠矛盾补丁。
- **提交信息**：默认简体中文，标题短直单一目的；详见 [docs/README.md](./docs/README.md)。
