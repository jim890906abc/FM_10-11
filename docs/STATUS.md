# STATUS（唯一進度來源）

- 最後更新：2026-10-11，session-01（Agent Hub，Claude Opus 5.5 xhigh，分支 `claude/20261011-805d`）
- **基準分支**：`claude/20261011-805d`（repo 目前唯一的分支；建立 `main` 前，Claude Code／Codex 的功能分支都從這裡開）

## 目前階段
**P0 設計定案**：FM v3 提案（方案 C）正在接受跨模型對抗審查，結論寫成 ADR-0003 並經使用者確認後，才進入 P1 實作。

## 現在允許的工作
- ✅ 閱讀文件、回答使用者問題、整理資料、改善文件。
- ✅ 主 session：主持對抗審查、整合結果、起草 ADR-0003 與 ROADMAP v1。
- ✅ 下載數據到本機 `data/`（`scripts/fetch_data.py`），只做格式／完整性檢查。
- ❌ 寫策略、研究引擎、回測程式。
- ❌ 跑任何回測或查看策略績效（封存期尚未切出，見 CLAUDE.md 硬規則 3）。

## 進行中
**對抗審查**（詳情見 [docs/reviews/2026-10-11-adversarial/](reviews/2026-10-11-adversarial/README.md)）
| 階段 | 狀態 |
|---|---|
| 1 盲測：研究者 A（Fable 5.1 max，`s_7357d7b64167`）、研究者 B（Opus 5.5 max，`s_ae178d44f376`） | ✅ 完成 → `outputs/A_stage1_fable.md`、`outputs/B_stage1_opus.md` |
| 2 交叉攻擊：新對話 A2（`s_42d3a1e8675c`）、B2（`s_21d7b8ffc775`） | ✅ 完成 → `outputs/A_stage2_fable.md`、`outputs/B_stage2_opus.md` |
| 3 獨立裁決：兩位裁判（Fable 5.1 max、Opus 5.5 max，全新對話） | 進行中 |

## 任務清單
| ID | 任務 | 前置 | 負責 | 狀態 |
|---|---|---|---|---|
| T-000 | 完成對抗審查三個階段，結果存進 `docs/reviews/2026-10-11-adversarial/outputs/` | — | 主 session | 進行中 |
| T-001 | 整合審查結果：起草 [ADR-0003](decisions/0003-final-architecture.md)、更新 [ROADMAP](ROADMAP.md)、拆出 P1 任務（每個任務含驗收條件） | T-000 | 主 session | 待辦 |
| T-002 | 使用者確認 ADR-0003 與 P1 任務清單 | T-001 | 使用者 | 待辦 |

P1 的任務會在 T-001 完成後列在這裡；在那之前，其他 session 沒有可領的實作任務。

## 待決事項（需要使用者）
1. 是否從 `claude/20261011-805d` 建立 `main` 並設為預設分支，讓新開的 Claude Code session 預設就看到這些內容。
2. 對抗審查完成後的方向選擇（T-002）。

## 已完成
- 2026-10-11：舊數據核對（Databento 原始檔 ↔ B-ADJ 逐分鐘 100% 一致；對 TradingView 日線扣除固定偏差後約 98.7% 全對）→ [報告](research/2026-10-11/data_audit_report.md)
- 2026-10-11：Google Drive 備份與本機逐位元組相同；建立 `scripts/fetch_data.py`（含 sha256 驗證）→ [DATA.md](DATA.md)
- 2026-10-11：舊系統 10 支前測策略審核（MNQ 只剩 VPL025 觀察，MCL 全數不建議）→ [MNQ](research/2026-10-11/MNQ_strategies_review.md)、[MCL](research/2026-10-11/MCL_strategies_review.md)
- 2026-10-11：Factor Minier v2 機制評估（部署路線無多重檢定、全樣本窺探）→ [評估](research/2026-10-11/factor_minier_mechanism_review.md)、[ADR-0001](decisions/0001-retire-factor-minier-v2.md)
- 2026-10-11：新目標可行性研究 → [報告](research/2026-10-11/new_goal_feasibility_research.md)
- 2026-10-11：FM v3 設計提案 → [HTML](design/fm_v3.html)、[Markdown](design/FACTOR_MINIER_V3_DESIGN.md)
- 2026-10-11：本機清理 Factor Minier v2（約 22.7 GB），只保留前測策略與其紀錄 → [清單](../archive/2026-10-11-session-01/fm_cleanup/)
