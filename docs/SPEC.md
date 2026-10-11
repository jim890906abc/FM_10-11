# SPEC — Factor Minier v3 開發規格

> 給所有開發 session 的技術規格。決策背景見 [ADR-0003](decisions/0003-final-architecture.md)；協作流程見 [COLLABORATION.md](COLLABORATION.md)；任務清單見 [tasks/](tasks/README.md)。
> 本檔與 ADR-0003 衝突時以 ADR 為準；本檔與程式衝突時，以本檔為準並開 issue 修正。

## 1. 系統總覽
```
Databento DBN ──► data（原始價連續序列＋bar 檔，切分 DEV / V / H / F）
                      │
calendar（交易日、DST、截止與強制平倉）  costs（成本、$500 風險口數）
                      │
機制卡（research/mechanism_cards） ─► 登記（ledger.registry） ─► families/<家族>（訊號）
                      │                                                │
                      └──────────────► engine（訊號 → 交易） ◄──────────┘
                                             │
                    nulls（虛無基準、K0 校準） ┤
                                             ▼
                    stats（Δp、EV、bootstrap、Romano–Wolf、LORD、DSR、PBO、EB、SPRT）
                                             │
                    ledger（每次評估都寫入） ◄─┤
                                             ▼
                    gate（唯一能讀 V／H／F 的固定守門程式） ─► reports/ ─► 前測（live，之後）
```

| 模組 | 路徑 | 職責 | 任務 |
|---|---|---|---|
| 共享契約 | `src/fm3/schemas.py`、`src/fm3/config.py`、`config/*.yaml` | 欄位、型別、設定 | integrator（變更走 `[contract]` PR） |
| calendar | `src/fm3/calendar/` | 交易日標籤、假日／提早收盤、DST、進場截止與強制平倉時間 | T-101 |
| ledger | `src/fm3/ledger/` | 試驗帳本、假說登記簿、指紋 | T-102 |
| data | `src/fm3/data/` | DBN 讀取、主力合約、連續序列、bar 檔、區域切分 | T-103 |
| costs | `src/fm3/costs/` | 成本模型、口數計算 | T-104 |
| engine | `src/fm3/engine/` | 決定性 1 分鐘回測 | T-105 |
| stats | `src/fm3/stats/` | 統計工具 | T-106 |
| nulls | `src/fm3/nulls/` | 虛無基準、翻號安慰劑、K0 校準 | T-107 |
| gate | `src/fm3/gate/` | 守門程式與封存區存取 | T-108 |
| families | `src/fm3/families/<family_id>/` | 已登記家族的訊號實作（A／B 兩份） | T-109 起 |
| dsl、agents、live | `src/fm3/{dsl,agents,live}/` | 第 2 個月以後 | — |

## 2. 目錄結構
```
config/            instruments.yaml、zones.yaml、execution.yaml（版本化設定）
data/              （git 忽略）raw/、bars/dev/、vault/{v,h,f}/、_downloads/
data_manifest/     每批數據的檔案清單與 sha256（進 git）
research/mechanism_cards/   機制卡 YAML（進 git）
registry/          假說登記簿與試驗帳本（只追加 JSONL，進 git）
reports/           守門報告、成本地圖等產出（只放小檔與 Markdown）
src/fm3/           程式（見第 1 節）
tests/             單元測試；tests/<module>/ 對應模組；fixtures ≤ 1 MB
scripts/           命令列工具（fetch_data.py 等）
```

## 3. 共享契約（`src/fm3/schemas.py`）
程式碼以 `schemas.py` 為準；以下是語義說明。

### 3.1 Bars（1 分鐘）
- 一列＝(root, ts)。價格是**原始合約價**（data 層選定的主力合約）；`adj_offset` 讓 `raw + adj_offset` 成為加法調整後的連續價，只給跨換月的長窗特徵用。
- `ts`＝bar **開始**時間（UTC）。這根 bar 的收盤在 `ts + 1 分鐘` 才知道，**任何在 `ts` 時刻使用該 bar OHLC 的程式都是前視**。
- 只有有成交的分鐘才有 bar，**不補值**。
- `session_date`：紐約 18:00 開盤，歸到下一個日曆日（例：週日 18:00 ET 起的 session 標為週一）。
- `flags`：`BarFlag` 位元（DEGRADED、HOLIDAY、EARLY_CLOSE、ROLL_DAY、EXCLUDED）。

### 3.2 Signals（家族輸出）
- `ts`＝**觸發訊號那根 bar 的開始時間**；engine 在**下一根 bar 開盤**進場。
- 必填 `side`（±1）、`stop_px`；`target_px`、`max_hold_min` 可為 NaN。
- 訊號函式簽名：`generate(bars: DataFrame, params: dict) -> DataFrame[SIGNAL_COLUMNS]`，必須是**因果的**（通過截斷測試，見第 11 節）。

### 3.3 Trades（engine 輸出）
欄位見 `TRADE_COLUMNS`。`r_net = net_pnl_usd / planned_risk_usd`；**勝＝`net_pnl_usd > 0`**（整筆部位，不准分批灌水）。

### 3.4 試驗帳本與登記簿
- `registry/ledger.jsonl`：每行一筆 `LEDGER_FIELDS`；`hash = sha256(本筆不含 hash 的 canonical JSON)`；`prev_hash` 串成鏈。**只追加**，任何修改都會讓驗證失敗。
- `registry/specs/<family_id>/<variant_id>.yaml`：登記的規格；`spec_hash` 是其內容的 sha256。**engine 拒跑未登記的規格**（gate 與正式評估路徑強制檢查；`purpose=debug` 例外但仍記帳）。
- 指紋：DSL 語法樹 hash（有 DSL 後）、進場時間集合的 Jaccard、日損益相關。Jaccard > 0.5 或相關 > 0.7 → 視為同一家族，共用試驗預算。

### 3.5 機制卡（`research/mechanism_cards/<card_id>.yaml`）
必填：`card_id`、`title`、`mechanism`（誰被迫交易、何時、為什麼不在乎價格）、`counterparty`、`markets`、`time_anchor`、`direction_logic`、`dose_variable`（劑量變數與預期方向）、`auxiliary_predictions`（≥ 2，含安慰劑窗口）、`falsifiers`（什麼結果代表機制不存在）、`literature`（含發表日期與已知衰退）、`prior`（0～1）、`expected_trades_per_year`、`exit_templates`（≤ 3）、`params`（≤ 12 組）、`author`、`review`（審查結論與否決理由碼）。

## 4. 時間與交易規則（`config/execution.yaml`）
- 時區 America/New_York。交易時段：18:00 ET（前一日曆日）到隔日 15:50 ET；**夜盤可以交易**（使用者確認）。
- 每天 **15:40 ET 起不准新進場**，**15:50 ET 強制平倉**（在 16:00 ET 美股收盤前；Topstep 規則）。任何持倉都不得跨過 16:00 ET。
- 結算窗口避開：MGC 13:28～13:31 ET、MCL 14:27～14:31 ET 不新進場、持倉在窗口開始時平倉，除非家族本身就是研究該窗口。
- 排除 session：`config/zones.yaml` 的 `excluded_sessions`（Databento 缺口日與其次一 session）與 `excluded_ranges`（MCL 上市第一週）。
- MCL 預設最短持倉 60 分鐘（`instruments.yaml` 的 `min_hold_min`），或只做事件窗口（ADR-0003 第 3 節）。

## 5. 成本、部位與 R
- **只交易微型合約**；全尺寸（NQ、ES、YM、RTY、GC、CL）只當研究歷史。訊號可在全尺寸 bars 上產生，**成本、滑價、口數一律用對應微型**（`config.micro_for_research_root`）。
- 口數：`qty = floor(500 / (停損距離 tick 數 × tick_value + 每口來回成本))`，至少 1、至多 `max_contracts`；若 1 口的風險就 > $500，該訊號**不交易**並記錄原因。
- 成本 v1：`commission_rt`（每口來回）＋每邊 1 tick 滑價；成本 v2（T-104）：依 root × 時段 × 波動分層，由 TBBO 校準。
- `planned_risk_usd = qty × |entry − stop| / tick × tick_value`；`r_net = net_pnl_usd / planned_risk_usd`。
- **績效標準**（ADR-0003 第 7 節）：每支策略勝率 ≥ 65%；淨 EV > 0，目標 ≥ 0.2R；組合每年 ≥ 300 筆。

## 6. 回測引擎語義（T-105）
1. 訊號 `ts=t` → 在 `t` 之後的**下一根存在的 bar** 開盤進場，加滑價（買進＋1 tick、賣出－1 tick）。
2. 停損：價格觸及即成交於停損價再加 1 tick 不利滑價；**跳空越過停損**時成交於該 bar 開盤（再加滑價）。
3. 停利（限價）：只有價格**超過**目標 1 tick（`take_profit_trade_through_ticks`）才算成交，成交於目標價。
4. 同一根 bar 同時觸及停損與停利 → **算停損**。
5. 時間出場：進場後 `max_hold_min` 到期的那根 bar **收盤**出場（＋滑價）。
6. 15:50 ET 強制平倉：在 15:50 那根 bar 的開盤出場；若沒有那根 bar，用之前最後一根的收盤。避開窗口同理。
7. 同一家族在同一 root 同時最多 1 個部位；新訊號在持倉期間忽略（記錄數量）。
8. 進場那根 bar 內也要檢查停損／停利（以開盤價進場後的 high/low）。
9. **決定性**：同樣輸入產生位元相同的輸出；不得使用系統時間或未設 seed 的亂數。
10. 輸出 `TRADE_COLUMNS`；另回傳診斷（忽略的訊號數、因風險過大跳過的訊號數）。

## 7. 統計定義（T-106）
| 名稱 | 定義 |
|---|---|
| 勝率 p | `mean(net_pnl_usd > 0)` |
| 幾何基準勝率 p_geo | 零漂移下先碰停損的機率近似：`SL / (TP + SL)`（以價格距離計） |
| 虛無勝率 p_null | 同出場規則下虛無基準（T-107）的勝率；**時間隨機**與**狀態／方向隨機**兩種都要算 |
| 超額勝率 Δp | `p − p_null`（兩種虛無都報；取較嚴者） |
| 所需超額 Δp* | `成本 ÷ (TP + SL)`（以同單位計） |
| EV | `mean(r_net)`；同時報美元 |
| 檢定單位 | **家族 × 交易日**的日損益（同日多筆、多合約先加總） |
| bootstrap | 以交易日為區塊；固定 seed |
| 家族內多重檢定 | Romano–Wolf（日區塊 bootstrap）調整後 p |
| 跨家族多重檢定 | 線上 FDR（LORD），目標 10% |
| DSR | Bailey & López de Prado；試驗數用帳本全部記錄，依報酬相關估計有效試驗數 `N_eff = (Σλ)² / Σλ²` |
| PBO | CSCV；S=8 或 10 區塊 |
| 經驗貝氏 | 低頻家族：對家族內變體的 EV 做收縮，報 `P(EV > 0)` |
| SPRT | H0：Δp = Δp*；H1：Δp = 收縮後 Δp × 0.5；α=β=0.1（前測評估用，不自動停） |

晉級門檻見 ADR-0003 第 4 節（gate 實作時一字不改照抄成常數，並在 `reports/` 標明 ADR 版本）。

## 8. 驗證流程
1. **K0 引擎校準（T-107，未通過不准找策略）**：1,000 個隨機策略假陽性 3～7%；植入 +4pp Δp、n=2,000 偵測 ≥ 80%；端到端植入單筆 Sharpe 0.07 偵測 ≥ 60%；翻號安慰劑假通過 ≤ 5%；NQ/ES 2010–2019 重現「前 30 分鐘 → 最後 30 分鐘」t ≥ 2；負對照（FOMC 前漂移 2015 後、未篩選大 K 棒回歸）不得通過；共用層植入 5 個 bug 被抓到 5／5。
2. **Dev 評估**：只用 DEV 區；每次都寫帳本；報告分段（2010–15、2016–19、2020–21、2022–23）。
3. **V**：凍結的家族由 gate 跑一次（最多兩批）。
4. **H**：加碼前一次性、組合層級；家族在 H 內 ≥ 250 筆才開封。
5. **F**：2026-07 起每月新數據自動封存，只做一致性與災難檢查。
6. **前測**：TopstepX Practice，每筆 $500 風險；評估指標見第 7 節，**不自動停止**，由使用者決定。

## 9. 研究流程與 agent 角色
機制卡（研究員）→ 對抗審查（**不同廠牌**模型，否決 ≥ 50%）→ 規格登記（≤ 24 變體、≤ 3 出場模板、≤ 12 組參數；每批 ≤ 15 家族、≤ 360 次試驗；全域每週 ≤ 200 次評估）→ 兩份獨立實作（Claude、Codex 各一，交易清單一致 ≥ 99.5%）→ 稽核（新 bug 一律寫成回歸測試）→ gate 判定 → 報告。
- 提假說的角色只看得到「過／不過」與失敗類別；**任何 session 都不得讀 `data/vault/`**。
- 禁止：自由發想 OHLCV 型態、用驗證結果調參、依通過率分配算力。

## 10. 編碼規範
- Python ≥ 3.11；`src/` 佈局；型別註記；公開函式要有 docstring 說明單位與時間語義。
- 純函式優先；不得有隱藏的全域狀態；所有亂數用明確 `seed`。
- 時間一律 tz-aware（UTC 存、America/New_York 做規則）；禁止 naive datetime 混用。
- 大檔用分塊讀取（VM 約 9 GB RAM）；不要一次載入多年 1 分鐘全部欄位。
- `ruff check .` 與 `pytest` 必須通過（CI：`.github/workflows/ci.yml`）。
- 測試不得連網、不得依賴 `data/`；用小型合成或截取的 fixtures（≤ 1 MB）放 `tests/fixtures/`。單元測試總時間 < 2 分鐘；慢測試標 `@pytest.mark.slow`。

## 11. 必備測試工具
- **截斷測試**：對任一訊號函式，用到時間 t 為止的資料算出的訊號，必須與用全部資料算出的 ≤ t 部分完全一致（T-105 提供 `assert_causal(generate, bars, params)`）。
- **未來擾動測試**：隨機改動 t 之後的資料，t 之前的訊號不得改變。
- **DST**：每年 3、11 月切換日前後的 session_date 與截止時間。
- **黃金檔**：engine 對手算的小案例（含跳空、同根碰停損停利、強制平倉）。

## 12. 數據存放
- `data/raw/<source>/<batch>/`：原始 DBN（`fetch_data.py` 或新數據的下載工具）。
- `data/bars/dev/<root>/<year>.parquet`：DEV 區 bars（BAR_COLUMNS）。
- `data/vault/{v,h,f}/<root>/<year>.parquet`：封存區，只有 gate 讀；研究 session 不得開啟。
- `data_version`：`<來源>-<批次>-<建置日期>`，寫進每筆帳本。

## 13. 未定事項（以 issue 或 STATUS 待決事項追蹤）
- 新數據到貨的格式與 Drive 位置（T-111）。
- 第二廠牌（Codex）實作者與審查者的可用性。
- TopstepX 前測執行層的範圍（沿用舊 adapter 或重寫）。
