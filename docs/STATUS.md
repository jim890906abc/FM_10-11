# STATUS（唯一進度來源）

- 最後更新：2026-10-11，session-01（Agent Hub，Claude Opus 5.5 xhigh，分支 `claude/20261011-805d`）
- **基準分支**：`claude/20261011-805d`（repo 目前唯一的分支；建立 `main` 前，Claude Code／Codex 的功能分支都從這裡開）

## 目前階段
**P1 開發中**：[ADR-0003](decisions/0003-final-architecture.md) 已 Accepted；開發規格 [SPEC.md](SPEC.md)、協作規則 [COLLABORATION.md](COLLABORATION.md)、任務清單 [tasks/](tasks/README.md) 已就緒。多個 session 可以平行開工。

## 現在允許的工作
- ✅ [tasks/](tasks/README.md) 裡「現在可做」的任務：**T-101、T-102、T-103、T-104、T-105、T-106、T-109**（互不衝突）。認領＝開 draft PR。
- ✅ 下載 Drive 舊數據（`scripts/fetch_data.py`）給 T-103 開發與測試用。
- ❌ 跑任何策略回測或查看策略績效：要等 T-103 切出封存區、T-107 K0 校準通過、T-108 守門程式完成。
- ❌ 讀 `data/vault/` 或 DEV 區以外的數據（只有 gate 可以）。

## 先導測試結果（2026-10-11）
- 用現有數據（MNQ、MYM，只用 DEV 區 2019-05～2023-12）跑了事先登記的 25 個試驗 → [報告](../reports/pilot_20261011/REPORT.md)。
- **結論：P1 開盤延伸回歸、P2 跳空回補、P3 大跌後夜盤反轉的「簡單版」都沒有生命跡象**（最大 t＝0.55；勝率約 43～64%，平均淨 R 多為負）。P4 收盤動能（校準錨點）在 2019–2023 的 MNQ 也沒有出現。
- P2 在 MYM 有 3 個變體 t ≤ −2（回補方向虧錢）；反過來做是看到結果後的新假說，若要測必須另外登記並計入試驗數。
- 下一步待使用者決定（見「待決事項」第 3 項）。

## 進行中
**對抗審查**（詳情見 [docs/reviews/2026-10-11-adversarial/](reviews/2026-10-11-adversarial/README.md)）
| 階段 | 狀態 |
|---|---|
| 1 盲測：研究者 A（Fable 5.1 max，`s_7357d7b64167`）、研究者 B（Opus 5.5 max，`s_ae178d44f376`） | ✅ 完成 → `outputs/A_stage1_fable.md`、`outputs/B_stage1_opus.md` |
| 2 交叉攻擊：新對話 A2（`s_42d3a1e8675c`）、B2（`s_21d7b8ffc775`） | ✅ 完成 → `outputs/A_stage2_fable.md`、`outputs/B_stage2_opus.md` |
| 3 獨立裁決：裁判 1（Fable 5.1 max，`s_65b9733e391b`）、裁判 2（Opus 5.5 max，`s_9fbccfba7977`） | ✅ 完成，兩位裁決一致 → `outputs/judge1_fable.md`、`outputs/judge2_opus.md` |

## 任務清單
見 [docs/tasks/README.md](tasks/README.md)（每個任務一個檔案，狀態以任務檔為準）。已完成：T-000 對抗審查、T-001 ADR-0003、T-002 使用者決定、T-100 開發骨架（`src/fm3`、`config/`、CI）。

## 待決事項（需要使用者）
1. （選擇性）是否從 `claude/20261011-805d` 建立 `main` 並設為預設分支。目前預設分支就是 `claude/20261011-805d`，可以直接用。
2. **新數據（T-111 的前置，使用者負責購買）**：
   - 全尺寸 NQ、ES、YM、RTY、GC、CL 的 Databento `ohlcv-1m`，2010-06 起到最新（研究用；Standard 方案含 16 年 L0）。
   - 微型 MNQ、MES、MYM、M2K、MGC、MCL 的 `ohlcv-1m` 補到最新（現有數據只到 2026-06-30）。
   - 微型合約最近 1 年的 `tbbo`（或 `mbp-1`）與 `trades`（成本與滑價校準）。
   - **（T-114 用）MNQ、MCL 前月合約 2026-06-30 起到最新的 `ohlcv-1m`**，用來重播舊 FM 前測策略、判斷它們是真的不行還是前測沒照策略走。
   - **（T-115 用）MNQ、MES 的 Databento `trades`＋`mbp-1`（或 `tbbo`），約 2023-01 至今**，給訂單流先導測試（ADR-0005）。
   - 每批數據附 `metadata.json`、`condition.json`；放進 Google Drive 後，主 session 會建 `data_manifest/` 與下載驗證。

3. **先導測試沒有生命跡象後的方向**：主 session 提議 [ADR-0005](decisions/0005-short-horizon-order-flow-track.md)（短週期／訂單流路線）與 [ADR-0004](decisions/0004-search-with-target-level-threshold.md)（用目標等級門檻重新開放 Factor Minier 式大規模搜尋，與機制家族並行）＋第二輪先導；工程任務 T-101～T-106 不受影響，照常平行進行。

## 已完成
- 2026-10-11：舊數據核對（Databento 原始檔 ↔ B-ADJ 逐分鐘 100% 一致；對 TradingView 日線扣除固定偏差後約 98.7% 全對）→ [報告](research/2026-10-11/data_audit_report.md)
- 2026-10-11：Google Drive 備份與本機逐位元組相同；建立 `scripts/fetch_data.py`（含 sha256 驗證）→ [DATA.md](DATA.md)
- 2026-10-11：舊系統 10 支前測策略審核（MNQ 只剩 VPL025 觀察，MCL 全數不建議）→ [MNQ](research/2026-10-11/MNQ_strategies_review.md)、[MCL](research/2026-10-11/MCL_strategies_review.md)
- 2026-10-11：Factor Minier v2 機制評估（部署路線無多重檢定、全樣本窺探）→ [評估](research/2026-10-11/factor_minier_mechanism_review.md)、[ADR-0001](decisions/0001-retire-factor-minier-v2.md)
- 2026-10-11：新目標可行性研究 → [報告](research/2026-10-11/new_goal_feasibility_research.md)
- 2026-10-11：FM v3 設計提案 → [HTML](design/fm_v3.html)、[Markdown](design/FACTOR_MINIER_V3_DESIGN.md)（核心已被對抗審查否決，改為歷史提案）
- 2026-10-11：跨模型對抗審查（盲測 → 交叉攻擊 → 雙裁判）→ [紀錄](reviews/2026-10-11-adversarial/README.md)、[圖解報告](reviews/2026-10-11-adversarial/report.html)、[ADR-0003](decisions/0003-final-architecture.md)（Accepted）
- 2026-10-11：建立私有 repo [`jim890906abc/lester`](https://github.com/jim890906abc/lester)，專做使用者的多標的 1H 頸線突破（原 T-116；停損＝平台另一側、停利 1.5R、留倉），規格與交接同步保存在 `handoff/lester/`
- 2026-10-11：先導測試（25 個試驗，DEV 區）→ 沒有生命跡象 → [報告](../reports/pilot_20261011/REPORT.md)
- 2026-10-11：開發骨架與規格：`src/fm3`（共享契約 `schemas.py`）、`config/`、CI、SPEC、COLLABORATION、13 個任務檔
- 2026-10-11：本機清理 Factor Minier v2（約 22.7 GB），只保留前測策略與其紀錄 → [清單](../archive/2026-10-11-session-01/fm_cleanup/)
