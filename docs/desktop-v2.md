# Desktop V2 蓝图

## 目标与三栏信息架构

将过渡性 React workbench 通过**减法重构**收口为“节点工作流优先”的极简产品壳（不绕开共享 Rust `patch / store / ai` 内核）：

- **左栏**：轻导航与 source/browser 最小职责；来源导入与 Markdown 大纲导出收口到顶部菜单。`Recovery` 仅保留 `Save Snapshot`、最近 snapshot restore 与最近 patch 的 `Load to Review`（后续继续下沉为次级入口）。
- **中栏**：固定为纯画布主舞台（`React Flow` 仅持视图状态，高频动作放在节点卡片内）。
- **右栏**：节点作用域的 assistant workspace，承接 `Context / Draft / Review`（当前默认 AI draft route 为 OpenAI-compatible LangChain，patch 仍是确认层）。

主界面长期只围绕 3 个问题：当前围绕哪个节点行动、当前来源为什么值得看、apply 后会发生什么。AI draft route 状态与 provider 诊断仅作轻量提示或次级入口，不抢主内容。

## 右栏 `Context / Draft / Review` 边界

- **`Context`**：解释当前节点、关联来源、证据与“为什么值得看”，保留当前来源的本地 provenance（至少文件路径与导入时间），不常驻额外 `Draft` handoff 提示。
- **`Draft`**：允许对话感强的 composer 与响应卡片，但作用域严格绑定当前 node，不引入 source-scoped draft state；可见 draft-op 卡片复用 `Review` 的人类化 node/source/chunk 解释，不退回 raw id。
- **`Review`**：回到 patch inspect / apply 确认层（长期形态更接近提交确认时刻，而非常驻工具页），直接回答 4 件事：改什么、为什么改、证据来自哪里、apply 后焦点落在哪。
- **顶部焦点提示**：始终显示当前焦点节点；打开来源上下文时一并标出当前来源，但在 `Draft` 中仍只表达 node-scoped 焦点，不把来源提示扩成新作用域。

## 必须保持的交互与状态语义

1. **导入聚焦**：导入 source 后优先选中导入 root node。
2. **焦点切换清空瞬态**：只要选中节点或打开的 source detail 发生变化，必须清掉瞬时 Review / apply 状态并回到 `Context`；仅同一节点、同一 source detail 刷新时才允许保留当前 Review 可见态。
3. **共享 Handoff Seam**：`source detail -> node context` 与 `source detail -> Draft` 的交接语义统一收口在共享 helper（`desktop/src/app-helpers.ts`），不得散回 `App.tsx` 分支；`Draft` 始终保持 node-scoped。
4. **来源阅读取证**：source detail 服务于 `Context` / cite / uncite，不做全局闲聊；对已被当前节点引用的 chunk，直接展示当前 `citation kind` 与 `rationale`，再决定保留或起草 uncite。
5. **Apply 末态契约**：apply 成功后优先聚焦新增节点（无新增节点则回当前节点），tree / canvas / right rail 对齐同一 focus node，右栏回到 `Context` 并清空瞬时 Review / source detail。
6. **Recovery 安全边界**：`Recovery -> Recent patches` 只允许载入 `Review`，不得直接 apply，也不得将 history / activity 抬回主舞台。

## 桌面端回归覆盖

执行统一回归门 `just default-path-gate`（完整 5 步见 [AGENTS.md](../AGENTS.md) 与 [cli.md](./cli.md)），其中桌面侧三步分别守住：

- `cd desktop && npm run test:logic`：右栏 `Context / Draft / Review`、`source detail -> Draft -> Review -> apply` 共享 handoff seam、高频 patch（`update / add child / cite / uncite`）三栏收口、imported-root 连续下钻及 apply 末态对齐。
- `python3 scripts/desktop_flow_smoke.py --json`：桌面主流程闭环、`next_focus_candidate` 与 `ai_status`。
- `python3 scripts/provider_smoke.py --provider openai --scenario source-root --json`：imported root 上的真实材料 draft / apply 路径。

## 明确不做

- 将 AI runs / Activity / Run Inspector、compare、artifact、raw payload 或重型调试面板回填到默认主界面
- 在画布层引入独立于 Rust 内核的 canonical 状态边界，或绕过 patch 直写状态
- 将右栏做成全局长聊天记录窗口

当前桌面推进优先级见 [roadmap.md](./roadmap.md)。
