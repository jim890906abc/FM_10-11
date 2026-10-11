# archive

歷史紀錄，不是新系統的程式碼。裡面的腳本用的是當時本機（`/home/test/Codex`）的絕對路徑，大多已經不存在，只供追溯與參考。

## 2026-10-11-session-01
| 資料夾 | 內容 |
|---|---|
| `data_audit/` | 數據核對：`dbn.py`（無依賴的 DBN 讀取器）、`audit_symbol.py`（B-ADJ ↔ 原始 DBN ↔ TV 日線）、`residual.py`、`degraded_check.py`、`summarize.py`、`tv_parity.py`，以及 `out/` 的比對結果。報告在 [docs/research/2026-10-11/data_audit_report.md](../docs/research/2026-10-11/data_audit_report.md) |
| `strategy_review/` | 子代理審核舊前測策略時用的重算腳本與輸出（報告在 docs/research/2026-10-11/） |
| `gdrive_verify/` | Google Drive 備份的下載、比對（Drive ↔ 本機）、還原工具與紀錄；新版下載工具是 [scripts/fetch_data.py](../scripts/fetch_data.py) |
| `fm_cleanup/` | 清理 Factor Minier v2 的腳本、保留清單（含 sha256）、刪除清單 |
