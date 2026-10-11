# STATUS（唯一進度來源）

- 最後更新：2026-10-11，session-01（Agent Hub，Claude Opus 5.5 xhigh，分支 `claude/20261011-805d`）
- **基準分支**：`claude/20261011-805d`（repo 目前唯一的分支；建立 `main` 前，Claude Code／Codex 的功能分支都從這裡開）

## 目前階段
**P1 準備中**：[ADR-0003](decisions/0003-final-architecture.md) 已 Accepted（2026-10-11，含使用者的 7 項決定）。P1 第一個任務（T-101 數據層）要等使用者提供新數據（見「待決事項」第 2 項）；T-102 帳本骨架可以先做。

## 現在允許的工作
- ✅ 閱讀文件、回答使用者問題、整理資料、改善文件。
- ✅ 下載數據到本機 `data/`（`scripts/fetch_data.py`），只做格式／完整性檢查。
- ✅ P1 任務清單中前置條件已完成的任務（目前：T-102）。
- ❌ 跑任何策略回測或查看策略績效：要等 T-101 把封存期（V／H／F）切出並記錄後（CLAUDE.md 硬規則 3）。

## 進行中
**對抗審查**（詳情見 [docs/reviews/2026-10-11-adversarial/](reviews/2026-10-11-adversarial/README.md)）
| 階段 | 狀態 |
|---|---|
| 1 盲測：研究者 A（Fable 5.1 max，`s_7357d7b64167`）、研究者 B（Opus 5.5 max，`s_ae178d44f376`） | ✅ 完成 → `outputs/A_stage1_fable.md`、`outputs/B_stage1_opus.md` |
| 2 交叉攻擊：新對話 A2（`s_42d3a1e8675c`）、B2（`s_21d7b8ffc775`） | ✅ 完成 → `outputs/A_stage2_fable.md`、`outputs/B_stage2_opus.md` |
| 3 獨立裁決：裁判 1（Fable 5.1 max，`s_65b9733e391b`）、裁判 2（Opus 5.5 max，`s_9fbccfba7977`） | ✅ 完成，兩位裁決一致 → `outputs/judge1_fable.md`、`outputs/judge2_opus.md` |

## 任務清單
| ID | 任務 | 前置 | 負責 | 狀態 |
|---|---|---|---|---|
| T-000 | 完成對抗審查三個階段 | — | 主 session | ✅ 完成 |
| T-001 | 整合審查結果：ADR-0003、ROADMAP v1、P1 任務 | T-000 | 主 session | ✅ 完成 |
| T-002 | 使用者回覆 ADR-0003 第 10 節的 7 項決定；ADR-0003 改為 Accepted | T-001 | 使用者 | ✅ 完成（2026-10-11） |
| T-101 | P1 第 1 週：原始價數據層（全尺寸 2010 起 + 微型補到今天）、交易日曆／DST／缺口／空白分鐘、`ts_event` 單元測試；V／H／F 隔離存放並寫 ADR 記錄切分 | 新數據到貨 | 開發 session | 待辦（等數據） |
| T-102 | P1 第 1 週：試驗帳本 + 假說登記簿骨架（只追加、hash 串接；引擎拒跑未登記規格），含單元測試 | — | 開發 session | **待辦（可領）** |
| T-103 | P1 第 1 週：成本可行性地圖（商品 × 時段 × 持倉 10/30/60/120 分鐘的 Δp*）＋ $0 錨點迴歸（只用 ≤ 2023-12） | T-101 | 開發 session | 待辦 |
| T-104 | P1 第 1 週：機制卡 30～40 張 → 不同廠牌對抗審查否決 ≥ 50% → 登記第 1 批（≤ 15 家族、≤ 360 次試驗） | T-102 | 開發 session | 待辦 |
| T-201 | P1 第 2 週：引擎 v0 + 兩種虛無基準 + 正負對照 + K0 校準 + 植入 bug 測試 | T-101、T-102 | 開發 session | 待辦 |

各任務的驗收條件見 [ROADMAP v1](ROADMAP.md) 與 [ADR-0003](decisions/0003-final-architecture.md)。

## 待決事項（需要使用者）
1. 是否從 `claude/20261011-805d` 建立 `main` 並設為預設分支，讓新開的 Claude Code session 預設就看到這些內容。
2. **新數據（T-101 的前置，使用者負責購買）**：
   - 全尺寸 NQ、ES、YM、RTY、GC、CL 的 Databento `ohlcv-1m`，2010-06 起到最新（研究用；Standard 方案含 16 年 L0）。
   - 微型 MNQ、MES、MYM、M2K、MGC、MCL 的 `ohlcv-1m` 補到最新（現有數據只到 2026-06-30）。
   - 微型合約最近 1 年的 `tbbo`（或 `mbp-1`）與 `trades`（成本與滑價校準）。
   - 每批數據附 `metadata.json`、`condition.json`；放進 Google Drive 後，主 session 會建 `data_manifest/` 與下載驗證。

## 已完成
- 2026-10-11：舊數據核對（Databento 原始檔 ↔ B-ADJ 逐分鐘 100% 一致；對 TradingView 日線扣除固定偏差後約 98.7% 全對）→ [報告](research/2026-10-11/data_audit_report.md)
- 2026-10-11：Google Drive 備份與本機逐位元組相同；建立 `scripts/fetch_data.py`（含 sha256 驗證）→ [DATA.md](DATA.md)
- 2026-10-11：舊系統 10 支前測策略審核（MNQ 只剩 VPL025 觀察，MCL 全數不建議）→ [MNQ](research/2026-10-11/MNQ_strategies_review.md)、[MCL](research/2026-10-11/MCL_strategies_review.md)
- 2026-10-11：Factor Minier v2 機制評估（部署路線無多重檢定、全樣本窺探）→ [評估](research/2026-10-11/factor_minier_mechanism_review.md)、[ADR-0001](decisions/0001-retire-factor-minier-v2.md)
- 2026-10-11：新目標可行性研究 → [報告](research/2026-10-11/new_goal_feasibility_research.md)
- 2026-10-11：FM v3 設計提案 → [HTML](design/fm_v3.html)、[Markdown](design/FACTOR_MINIER_V3_DESIGN.md)（核心已被對抗審查否決，改為歷史提案）
- 2026-10-11：跨模型對抗審查（盲測 → 交叉攻擊 → 雙裁判）→ [紀錄](reviews/2026-10-11-adversarial/README.md)、[圖解報告](reviews/2026-10-11-adversarial/report.html)、[ADR-0003](decisions/0003-final-architecture.md)（Accepted）
- 2026-10-11：本機清理 Factor Minier v2（約 22.7 GB），只保留前測策略與其紀錄 → [清單](../archive/2026-10-11-session-01/fm_cleanup/)
