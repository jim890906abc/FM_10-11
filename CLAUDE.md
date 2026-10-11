# CLAUDE.md — Factor Minier v3（repo：FM_10-11）

> 給**所有 AI session** 的開工說明：Claude Code（本機／雲端）、Agent Hub 上的 Claude API 對話、Codex 都適用。
> 人類讀者請看 [README.md](README.md)。本檔與 [docs/STATUS.md](docs/STATUS.md) 衝突時，以本檔的硬規則為準，進度一律以 STATUS 為準。

## 1. 這個專案在做什麼
重新打造一套「量化策略研發系統」（第三代 Factor Minier），產出 **CME 期貨當沖**策略組合：
- 每支策略與組合**勝率 ≥ 65%**，扣除手續費與滑價後**單筆期望值明顯為正**；
- 全部策略加總**每年 ≥ 300 筆**交易（越多越好），**單一策略**的交易數要足以做統計驗證；
- 散戶等級延遲、API 自動下單；目前標的 MNQ、MCL、MGC、MYM，可擴充。

完整目標與限制：[docs/GOAL.md](docs/GOAL.md)。上一代（v2）已退役，原因見 [ADR-0001](docs/decisions/0001-retire-factor-minier-v2.md)。

## 2. 開工流程（每個 session 都一樣）
1. 讀完本檔 → 讀 [docs/STATUS.md](docs/STATUS.md)（**唯一的進度來源**）→ 讀 STATUS 指到的文件。
2. 看 STATUS 的「**現在允許的工作**」。不在清單上的事不要做。
3. 從「**任務清單**」領最上面一個「待辦」且前置條件已完成的任務；在 STATUS 把它標成「進行中（session／日期／分支）」，先 commit 這個認領。
4. 分支：Agent Hub 會綁定分支，**就用綁定的分支**；Claude Code／Codex 從目前的基準分支（見 STATUS「基準分支」）開 `feat/<任務ID>-<簡短名稱>`。
5. 做完：跑測試與檢查 → 更新 STATUS（任務狀態、下一步、待決事項）→ 依 [docs/handoffs/TEMPLATE.md](docs/handoffs/TEMPLATE.md) 寫交接 → 小而清楚的 commit → push →（Claude Code／Codex）開 PR。
6. 需要使用者決定的事：寫進 STATUS「待決事項」並**停下來問**，不要猜。

Claude Code 可用斜線指令：`/next`（照上面流程領任務）、`/handoff`（收尾與交接）。

## 3. 硬規則（違反＝該工作作廢）
1. **機密不進 repo**：API key、token、帳號資訊、`.env`、TopstepX／Databento 憑證都不得寫進任何檔案或 commit 訊息。
2. **數據不進 git**：`data/` 已忽略；用 `python3 scripts/fetch_data.py` 取得（見 [docs/DATA.md](docs/DATA.md)）。
3. **封存期（holdout）**：在 docs/decisions 正式記錄封存切分**之前，不得對任何數據跑探索性回測或查看策略績效**。記錄之後，封存期數據只有「發佈流程」能讀；任何 agent 不得讀取、統計或畫圖。
4. **試驗帳本**：帳本建好後，每一次策略評估（含參數變體、不同標的、失敗的嘗試）都必須寫入，不得繞過。
5. **價格尺度**：百分比、ATR、距離類特徵一律用**原始合約價**；B-ADJ 調整價只用於連續圖與跨換月損益。
6. **已知數據問題**：2020-02-28、2020-06-30／07-01 是 Databento 缺口，要標記排除；MGC 只用 2020 年後；MCL 上市第一週（2021-07-12～16）丟棄。
7. **設計定案前不實作**：[ADR-0003](docs/decisions/0003-final-architecture.md) 不是 Accepted 之前，不寫策略、研究引擎或回測程式。
8. **不碰舊系統**：本機 `/home/test/Codex/factor_minier_topstepx_paper`（前測中的舊策略）不屬於本 repo，只能讀。
9. **數字可重現**：報告裡的每個數字都要能用 repo 內的程式重算，並寫明數據版本與期間。
10. **不改歷史**：不 force-push、不改寫已推送的 commit。

## 4. 環境差異
| 環境 | 怎麼辨識 | 數據 | 注意 |
|---|---|---|---|
| Agent Hub（Claude API，使用者的 VM） | 工作目錄 `/root/agent-hub-workspaces/...` | 可用 `fetch_data.py` 從 Google Drive 下載 | 分支由 Agent Hub 綁定，不能換分支或建分支 |
| Claude Code 本機（同一台 VM） | `/home/test/Codex` 存在 | 同上 | VM 約 9 GB RAM、swap 常滿：讀 1 分鐘 CSV 要分塊（chunksize），不要一次全載入 |
| Claude Code 雲端 | 全新容器，沒有 `/home/test` | 需要時才下載，例如 `fetch_data.py MCL`（全部約 357 MB 下載、1.36 GB 解壓） | 單元測試用小型樣本，不依賴完整數據 |
| Codex 等其他 agent | 讀 [AGENTS.md](AGENTS.md) | 同上 | 規則同本檔 |

## 5. 目錄地圖
```
CLAUDE.md / AGENTS.md / README.md
docs/
  STATUS.md            進度、允許的工作、任務清單、待決事項（唯一進度來源）
  GOAL.md              目標、限制、成本、標的
  ROADMAP.md           里程碑（草案，ADR-0003 後定稿）
  DATA.md              數據來源、品質核對結果、已知問題、取得方式
  design/              設計提案（FM v3 提案 + 圖解 HTML）
  decisions/           ADR：重大決策與理由
  reviews/             對抗審查（提示詞、各模型答案、裁決）
  research/2026-10-11/ 數據核對、舊策略審核、機制評估、可行性研究
  handoffs/            每個 session 的交接
scripts/fetch_data.py  從 Google Drive 下載並驗證數據到 data/
data_manifest/         數據備份的檔案清單與 sha256
archive/               2026-10-11 審核用的腳本與輸出（歷史紀錄，不是新系統的程式）
```

## 6. 溝通與風格
- 對使用者用**繁體中文**；文件用繁體中文；程式碼、識別字與程式註解用英文。
- 先講結論，再講依據；數字附來源或可重算的腳本；不確定就明說。
- 小步提交，commit 訊息寫清楚「改了什麼、為什麼」。
