# 路线图与优先级

## 核心命题

- **底层命题**：patch-first 的本地工作区模型是否足以统一支撑 CLI、GUI、AI 与来源证据链路。
- **当前阶段命题**：如何通过减法，把过渡性桌面 workbench 收口为极简产品壳，并让默认 LangChain AI 路径稳定可回归。

## 已落地阶段

1. **CLI 内核**：工作区初始化、节点 CRUD、canonical patch 校验与应用、完整快照与安全恢复、Markdown outline 导出。
2. **资料导入**：Markdown / TXT 导入、初始节点树与 source / chunk 关联。
3. **AI 生成 patch**：`ai expand` / `ai explore`、request / response 契约、OpenAI-compatible LangChain 默认主路 + external runner 与本地审计。
4. **来源与证据**：source link、chunk link、显式 evidence citation（`direct` / `inferred` + `rationale`）。
5. **桌面端过渡壳**：Tauri v2 命令桥 + React Flow 画布 + 三栏 workbench，已验证共享 Rust 内核可复用。

## 当前优先级与下一步切口

以下顺序同时代表短期执行切口与下一阶段投入方向（桌面减法规范见 [desktop-v2.md](./desktop-v2.md)，验证门见 [cli.md](./cli.md)）：

1. **桌面默认界面减法重构**
   - 列出并执行默认界面的保留项、次级入口项与移除项，进一步收紧左栏轻导航、中栏画布、右栏 `Context / Draft / Review` 职责与切换语义。
2. **默认 AI draft route 稳定化与真实验证**
   - continuity 主线的 mounted 测试已基本封口，重点转向 LangChain + external runner 的真实凭据验证、失败分类、凭据诊断、重试提示与 smoke 回归；仅在直接影响默认路径稳定性时补强 compare / fallback。
3. **Patch Review 可读性提升**
   - 顶部直接说明“改什么、为什么改、证据来自哪里、apply 后焦点去哪”，稳定露出 provenance，默认以人类可读语义替代 raw id。
4. **Source / Evidence 连续工作流增强**
   - 强化 `source detail -> node context -> cite/uncite -> Draft -> Review -> apply`，让来源卡片清楚解释“为什么值得看”，并在 source detail 中直接呈现已引用 chunk 的 `citation kind` / `rationale`。
5. **历史与恢复入口轻量化**
   - 将 snapshot、patch history、AI replay 持续做轻做清晰，守住“次级入口 + 只载入 Review、不直接 apply”的边界。
6. **回归与 compare 稳定性体系（全程持续项）**
   - 持续加厚 `desktop_flow_smoke.py`、`provider_smoke.py`、`runner_compare.py` 与 `npm run test:logic`；在 `source-root` / `source-context` 上继续缩小 compare-only offline lane 与真实成功 runner 的语义漂移并细化字段级结构归因。

## 暂缓 / 当前不优先

- PDF 导入与 PNG / PDF 导出
- 新增平行 AI provider 接入路径
- 重型 evidence 视图与通用 Intent Layer 大重构
- 在桌面主舞台回填 AI runs / Activity / Run Inspector 或绕过 patch 直写状态
