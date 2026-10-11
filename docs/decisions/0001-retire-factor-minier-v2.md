# ADR-0001：退役 Factor Minier v2
- 狀態：Accepted
- 日期：2026-10-11
- 決策者：使用者（依 session-01 的審核結果）

## 背景
Factor Minier v2 讓 LLM agent 自由發想 OHLCV 因子、在全期數據上回測挑選，最後 10 支策略進入 TopstepX Practice 前測。2026-10-11 的審核發現：
- 部署路線**沒有多重檢定**：約 22,884 個策略 × 5 個目標 R，驗證時 attempt_count = 1；用合理試驗數重算 Deflated Sharpe，沒有一支達標。
- **全樣本適應性窺探**：agent 看著全期 PF 迭代 v1～v5，沒有任何封存 holdout。
- 前測 2026-08-25～09-16：16 筆、淨虧 $2,769；若回測為真，出現這個結果的機率約 0.6%。
- 實作問題：某因子空單條件永遠不成立、某因子單位錯誤；百分比門檻算在調整價上。
- 治理機制龐大（約 33.6 萬行、188 個 schema），但擋的是程序風險，不是統計風險。

詳見 [機制評估](../research/2026-10-11/factor_minier_mechanism_review.md)、[MNQ 審核](../research/2026-10-11/MNQ_strategies_review.md)、[MCL 審核](../research/2026-10-11/MCL_strategies_review.md)。

## 決定
1. 停用 v2 的研究流程（prompt lab、各節點、dashboard、admin），刪除其程式、runtime、索引與 agent 對話紀錄（本機約 22.7 GB）。
2. **保留**前測中的 10 支策略及其紀錄（本機 `/home/test/Codex/factor_minier_topstepx_paper`、可攜包 v3、各策略程式／註冊檔／驗證紀錄、MCL warmup 數據），清單見 [fm_cleanup](../../archive/2026-10-11-session-01/fm_cleanup/)。
3. 新系統（v3）在本 repo 從頭重建，不沿用 v2 的程式碼；v2 的教訓寫進設計。

## 2026-10-11 補充：前測結論未定
前測 16 筆的虧損**不能**單獨證明策略失敗：審核同時發現前測轉接程式和回測有多處不一致（不換月、原始價 vs 調整價、停損下限、假日交易、口數上限等）。「回測證據薄弱」（沒有多重檢定、沒有封存期）是確定的；「策略在樣本外是否有效」要等 [T-114](../tasks/T-114.md) 用 2026-07 以後的新數據重播才能判斷。

## 後果
- 舊數據只剩 Google Drive 備份（見 [ADR-0002](0002-data-source-and-storage.md)）。
- 前測策略的去留由使用者另外決定（審核建議：MNQ 只留 VPL025 觀察；MCL 的 ECF7304、VP 只做影子追蹤）。
