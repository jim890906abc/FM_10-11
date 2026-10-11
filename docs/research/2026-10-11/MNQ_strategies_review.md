# Factor Minier — MNQ 五策略審查報告（2026-10-11）

審查範圍：`VPL025`、`volume_price_divergence.v1`（下稱 VPD）、`plasticity.close_plasticity_break.v2`（PLAS）、`week_open_swing_spacing.v5`（WOSS）、`paradox.ohlc_contradiction_resolution.v3`（PARA）。
方法：全程唯讀，沒有碰任何服務、broker 或 API。我讀了 builder 原始碼、validation bundle、legacy 診斷、Prompt Lab 規則、adapter 原始碼、`runtime/events.jsonl`／audits／shadow。另外用 15m／5m CSV（只取 `usecols`，一次只處理一個檔）做了獨立重算：先拿 vendored builder 重播，確認 baseline 交易可以重現，再做濾網消融、raw 與 adjusted 價格的對照、一個通用突破基準，以及單槽 router 模擬。分析腳本放在 `analysis_scripts/`（t2–t14.py）。

---

## 0. 結論總表

| 策略 | 週期／方向 | 回測（官方 bundle） | 我的判定 | 最關鍵理由 |
|---|---|---|---|---|
| VPL025 | 15m／只做多 | 201 筆，0.215R，勝率 72%，PF 2.27（2021-07～2026-06，**全樣本、legacy 污染**） | **Watch**（五個裡唯一值得繼續跑的） | 核心邏輯穩健：參數擾動後仍有 0.20–0.22R；拿掉挖出來的濾網後還有 0.12R，t≈4.0，而且每年都是正的。但兩個濾網是 in-sample 挖出來的，貢獻了約 0.09R，而且其中一個是 adjusted 價的百分比門檻。合理預期約 0.10R，不是 0.2R |
| VPD | 15m／多空 | 132 筆，0.237R，PF 1.62 | **Drop**（勉強；若一定要留一個突破型，只有它可列候補） | 多單 40 筆 0.02R，edge 全部來自空單。DSR 在 N≥100 時 <0.36。和 PLAS 有 25 筆同一根 K 棒進場。發現期（2022）t=0.88 |
| PLAS | 15m／多空 | 112 筆，0.261R，PF 1.66 | **Drop** | 多單 38 筆 −0.01R。live 會多收進來的 raw-only 訊號是 −0.12R（n=59）。`min_body_fraction` 與 `direction_floor` 在樣本裡完全沒作用。非 RTH 的交易 −0.14R |
| WOSS | 5m／多空 | 163 筆，0.211R，PF 1.67 | **Drop** | 有 UTC 星期一～三的日曆濾網。builder 一共發 4,337 個可交易訊號，平均 −0.11R；edge 只存在於 0.33% 停損下限篩出來的 4%（181 筆，0.15R）。raw-only 是 −0.04R。live 期間 62 個訊號裡 61 個被下限擋掉。這是家族裡的 v5 |
| PARA | 15m／名義多空，實際只做多 | 108 筆，0.271R，PF 1.81 | **Drop** | 公式有 bug：每根 K 棒的值最小只有 −0.1675，所以 `score ≤ −0.28` 不可能成立，空單永遠不會觸發。強空 K 棒反而算成正值。raw-only −0.01R。2023–24 驗證窗 t=0.47 |

系統自己的結論其實和我差不多：四個 v2 策略的 `qualification/result.json` 全部是 **`INSUFFICIENT_EVIDENCE`**（缺 `attempt_denominator_complete`）。`factor_minier/research/MNQ/CURRENT_STATE.md:12,17-21` 也寫了 VPL025「not currently verified」，Protocol 2.0 下 MNQ 的 Main／Satellite／Candidate 驗證數全都是 0。Practice 設定卻把 VPL025 標成 "Main"。

---

## 1. 五個策略共通的問題

### 1.1 研發流程本身就是大規模 p-hacking 機器，評估卻用「1 次試驗」
- `factor_minier_prompt_a_product/PROMPT_LAB_OBJECTIVE.md`（prompt_b 內容相同）：
  - 第 3 行：「持續記憶」聊天室。每一批都看得到過去所有批次的績效，所以搜尋是 outcome-exposed 而且會自我調整。
  - 第 24 行：研究自由度不設上限，可以任意調參；明文規定「不得因為複雜、可能過擬合、經濟故事不足……而自行淘汰」，防過擬合「留到後續框架」。
  - 第 26 行：同一家族最多 5 版。WOSS 是 v5，PARA 是 v3，PLAS 是 v2。WOSS 的 v3、v4 也進了 validation（`prelive-r2-prompt-a-b572-r1` 的 mR 是 0.162，`b573-r1` 是 0.173），v5 是迭代後最好的那一版。
- 搜尋規模：prompt_b 有 1,209 個 MNQ 15m batch，prompt_a 有 905 個 MNQ 5m batch，每批 6 個策略，約 **12,700 個 MNQ 策略**，每個再試 5 種 Target-R，約 6.3 萬個 cell。其中 **83 個 MNQ** 進了 `factor_minier_strategy_validation/runs`，**83 個全部 INSUFFICIENT_EVIDENCE**。這四個是按 mean R 排名挑出來的前段。83 個候選的 PF 都落在 1.3–2.0、mR 都落在 0.15–0.28，同質性非常高，這更像同一個樣本特徵被反覆重新命名，而不是 83 個獨立的 edge。
- 統計檢定用錯了試驗數：每個 bundle 的 `qualification/selection.json` 寫 `attempt_count: 1`，`deflated_sharpe.csv` 寫 `effective_trial_count: 1.0`、`expected_max_null_sharpe: 0.0`。也就是 DSR 完全沒有 deflate。報出來的 DSR 0.99 沒有意義。
- 我用 Bailey–López de Prado 的 DSR 重算（含偏態與峰態；見 `analysis_scripts/t7.py`）：

| 策略 | 每 session SR | 年化 | DSR N=1 | N=100 | N=1,000 | N=12,600 |
|---|---|---|---|---|---|---|
| VPD | 0.064 | 1.01 | 0.99 | 0.35 | 0.12 | 0.03 |
| PLAS | 0.070 | 1.10 | 1.00 | 0.44 | 0.17 | 0.05 |
| WOSS | 0.072 | 1.14 | 1.00 | 0.47 | 0.18 | 0.05 |
| PARA | 0.076 | 1.21 | 1.00 | 0.53 | 0.24 | 0.08 |
| VPL025 | 0.138 | 2.19 | 1.00 | 0.99 | 0.93 | 0.79 |

就算只把「進 validation 的 83 個」當試驗數（N≈100），四個 v2 策略的 DSR 也只有 0.35–0.53，等於雜訊的最大值。VPL025 的 Sharpe 高很多，在 N≈1,000（legacy 有 246 個 model key 再乘上 target 數）時還有 0.93。這是 VPL025 與其他四個最根本的差別。

### 1.2 樣本與指標
- strict 日曆從 **2021-06-28** 才開始。`mnq_calendar_quality_flags.csv` 中 2019、2020 年的 `strict_eligible` 是 0，原因是早期 MNQ 1m 資料缺分鐘。所以 2020 的資料缺口（02-28、06-30／07-01）**不影響**這五個策略，但樣本裡也沒有 2020 崩盤那種行情。
- v2 bundle 的 `span_years` 是 7.15（從 2019-05 起算），實際有效樣本只有約 5.0 年，所以 `trades_per_year` 被**低估約 30%**（VPD 報 18.5／年，實際約 26）。`annual_stability` 把 2019、2020 兩個零交易年算進 8 個 coverage year。
- 交易集中在 2022（高波動的熊市）：VPD 58/132、PLAS 42/112、WOSS 62/163、PARA 43/108，大約佔四成。原因是 0.33% 停損下限本質上是一個波動率濾網（見 1.4）。2023 年低波動慢牛，四個都很弱（PLAS 0.14R、WOSS −0.02R、PARA 0.05R）。
- bundle 裡的 discovery／validation／confirmation 分段（batch manifest 中 discovery 到 2022 為止）**不是 OOS**：LLM 寫策略時就已經看過全段績效。`temporal_diagnostic.json` 自己也標了 `historical_temporal_diagnostic_not_true_oos`。

### 1.3 執行假設（回測）
- 時間戳：`ts_event` 是 bar 開始時間。訊號在 bar 收盤後產生，下一根 bar 開盤進場。我用 vendored builder 在 adjusted 15m／5m 資料上重播，baseline 交易的 `signal_ts` 與 builder 訊號 bar 的 ts_event **100% 對上**（VPD 132/132、PLAS 112/112、PARA 108/108、WOSS 163/163）。`entry_ts` 是下一根 bar 開始。**沒有發現 look-ahead。** VPL025 用我的獨立引擎得到 205 筆、0.208R，官方是 201 筆、0.215R，吻合。
- 碰撞處理採 `stop_first`（保守）。跳空時以開盤價成交（`gap_risk_semantics`，風險不設硬上限）。
- 成本：v2 是每邊 0.5 USD 加每邊 2 tick（`execution-contract.json`）；VPL025 診斷是每邊 1 USD 加每邊 2 tick；live 常數是來回 1 USD（`src/fm_topstepx_paper/execution.py:15`）；Prompt Lab 寫的是固定來回 3 USD（`PROMPT_LAB_OBJECTIVE.md:14`）。**四套成本數字互相不一致**，但量級都合理。MNQ 1 tick 是 0.25 點 = $0.5，模型每口來回約 $3–4，對比 v2 每口風險中位數約 $160–180，大約是 0.02R／筆。成本不是主要風險，滑價也不是；真正的風險在選樣與多重檢定。
- 少量的日曆前視：strict 日曆是用「整個 session 是否有完整 1380 根 1m bar」來排除 session（包括假日與半日盤），盤中當下並不知道這件事。live 沒有做這種排除（見 1.5）。

### 1.4 0.33% 停損下限套在 adjusted 價上，這才是 v2 策略真正的選樣器
- `vendor/factor_product/factor_minier/factors/pure_ai_batch_170_primitives.py:13,38-46`：`_STOP_FLOOR = 33/10000`，要求 `close − stop ≥ 0.33% × close`，而 stop 就是訊號 K 棒的另一端。換句話說，**訊號 K 棒從收盤到另一端的距離至少要有 0.33%**（現在約 96 點）。WOSS 的 builder 不在 builder 內檢查這一條（`pure_ai_batch_427_common.py:62-65`），改由執行層 `stop_floor_fraction 0.0033` 拒絕；live 端在 `execution.py:157-160`。
- 回測用的是加法 back-adjusted 價。依 `segment_offsets.csv`，2021–22 年 offset 約 3,300–3,400 點，adjusted/raw 中位數約 1.26（`t4.py`），所以**那段歷史的實際下限是 raw 價的約 0.41%**；2025–26 年約 1.01–1.06。live 用 raw 價，下限就是 0.33%。
- 重播結果（`t9.py`、`t10.py`、`t12.py`）：同一個 builder 改餵 raw 價，2021–22 會多出 38（VPD）／48（PLAS）／34（PARA）個訊號，比 adjusted 多 45–64%。這些「raw-only」訊號就是 live 在同樣波動環境下會做、但回測從來沒有包含的交易。它們的表現：
  - VPD raw-only：n=51，**+0.28R**（相對穩健）
  - PLAS raw-only：n=59，**−0.12R**
  - PARA raw-only：n=49，**−0.01R**
  - WOSS raw-only：n=83，**−0.04R**；不設下限的全部訊號 n=4,337，**−0.11R**（t=−6.7）
- 通用基準（`t8.py`）：「15m 收盤突破前 N 根高低點、實體 ≥ 門檻、停損放訊號棒另一端、0.33% 下限、目標 1.5–2R、最多持有 12 根、15:45 強平」，N=4／12／16 的 mean R 分別是 **−0.05／−0.05／−0.04R**（約 1,250–1,600 筆），多空都是負的。四個 v2 策略只是在這 1,300 筆左右的事件中，各自用一組「概念」條件挑出大約 10%（110–160 筆）。從均值約 −0.05、標準差約 1.1 的母體裡挑 120 筆，差距 +0.3R 大約是 3 個標準誤。在上萬個候選規則中找到這樣的子集一點也不難。

### 1.5 Live adapter 與回測不一致的地方（MNQ 相關）
1. **沒有換月處理**：`market.py:29-43` 只在程式啟動時找一次 active contract（`cli.py:88/167/230`），執行中不會換月。09-16 失敗的單是 `CON.F.US.MNQ.U26`（`runtime/state.json` 的 prepared）。依 `segment_offsets.csv` 的規律（2025-09-16、2025-12-16、2026-03-17 都是交割週星期二的 session），TV 研究資料在 2026-09-15 session 就已經換到 Z26。所以 09-16 這筆單下在研究資料已經換掉的近月合約上，並得到「error code 9」。我**無法證實**兩者有因果關係，但這至少是一個未處理的分歧。
2. **Bracket 以實際成交價為基準**：`client.py:439-445` 用 tick 偏移下停損與停利。audit 顯示 M5PSC003 成交比預期好 25 tick，停損觸發價也跟著移動（`audits/practice-2026-08-28.json`）。回測的停損是結構性價位（訊號棒的低點／高點），兩者在開盤跳空時會有差距。
3. **假日與半日盤**：回測排除，live 照常交易。09-07 勞動節 ECF7304 就在半日盤下單，之後遇到「instrument is not in an active trading status」（`incidents/20260907T170010Z-*.json`）。
4. **MNQ 沒有 live 與研究的訊號 parity 證據**：只有 MCL 有授權檔加 `signal_parity_passed`（`strategy.py:468-529`、`evidence/mcl-practice-forward-v1/authorization.json`，策略清單只有 5 個 MCL）。`tests/test_strategy_set.py` 對 MNQ 只測「能接受一根 bar」和 PARA 的暖機。`runtime/shadow/live-bars.jsonl` 的 2,515 筆 bar_parity **全部是 `missing_shadow`**，沒有可用的即時比對。
5. **Router 沒有記錄是誰被擋**：`signals_not_routed` 的 payload 只有 `{"reason":"local_slot_occupied"}`，共 27 次。事後無法知道哪個策略被擋掉，也就無法估計選樣偏誤。
6. **部位大小**：`execution.py:162-168` 每筆風險 $500、取整數口。在 MNQ 約 29,000 點時，v2 策略有 68–77% 的交易只能下 1 口，4–12% 會因口數為 0 被拒；VPL025 有 88% 是 1 口、10% 被拒（`t4.py`）。實際每筆風險會在 $200–490 之間跳動，用美元評估前瞻結果時雜訊很大。

---

## 2. 逐策略審查

### 2.1 VPL025（15m，只做多，target 0.8R，最多 24 根）

**訊號在做什麼**（`factor_minier/tools/research_scans/MNQ/15m/legacy_revalidation_v1/vpl025_builder.py`）
- 只在 RTH 9:30–16:00 運作（`:179-180`），維護當日 RTH 的 VWAP（以 typical price 加權，`:191-195`）、Wilder ATR14、80 根成交量均值。
- 啟動條件（arm，`:234-248`）：在開始時間 9:45–11:00 的 bar 上，收盤 ≥ RTH 開盤 + 0.85 ATR、收盤 > VWAP、收在當日區間 72% 以上、陽線；而且**前一日 RTH 收盤位置不能落在 [0.65, 0.80]**（`:222-233`）。
- 回測確認（`:250-262`）：low ≤ VWAP + 0.25 ATR 且收盤 ≥ VWAP + 0.02 ATR，同時記下回測的最低點。
- 進場（`:270-283`）：開始時間 10:45–11:30 的 bar，陽線、收盤位置 ≥ 0.70、實體比例 ≥ 0.16、量比 ≥ 0.45，下一根開盤進場。每個 session 只做一次。
- 停損（`:285-288`）：min(RTH 低點, 回測低點) − 0.08 ATR。風險要 ≤ 7 ATR，而且 **0.38% ≤ 風險/價格 ≤ 0.8%**（`:290-298`，套在 adjusted 價上）。
- 目標 0.8R（淨成本後），15:45 強平。實際出場：force_flat 101 筆（50%）、target 74 筆、stop 26 筆。**本質上是「強勢早盤日在 11 點附近買進、抱到收盤」，停損放在當日低點。**

**經濟邏輯**：這是五個裡面唯一有可信機制的。強勢開盤後回測 VWAP 再收復，對應機構分批執行與庫存延續，文獻裡有 intraday momentum（開盤段報酬可以預測尾盤報酬）。我的基準（`t5.py`）：所有 strict 日 11:15→15:45 做多平均 +1.6 bps；早盤 >50 bps 且收在高位的日子 +5.4 bps；VPL025 訊號日 **+15.5 bps**，勝率 74%。但「排除前日收盤位置 0.65–0.80」在 registration 裡被寫成 *"avoids the historically selected inventory band"*，這是赤裸的樣本內挖洞，沒有任何經濟理由。

**實作**：DST 與時間判斷正確（`:68-85`，以 bar 開始時間計）；用完成的 bar 收盤判斷，下一根開盤進場，沒有前視。legacy diagnostic（`research/results/MNQ/15m/legacy-diagnostics/c555c814…/summary.json`）在 +1000 點平移壓力測試下，事件集從 201 變成 205（8 個只在原始、12 個只在平移後出現），結果是 `NON_ADMISSIBLE_TRANSLATION_BLOCKED`，原因就是上面那個百分比風險窗。live 用 raw 價，所以風險窗的實際位置和 2021–22 的回測不同（當時 raw 等效約 0.47%–0.98%）。

**統計穩健性**
- 樣本 2021-07～2026-06 共 201 筆，每年都是正的（2021 0.13／2022 0.32／2023 0.26／2024 0.13／2025 0.25／2026H1 0.20），每筆 t 約 5.0。
- 但 `run_mnq15_research.py` 裡 VPL 有 26 個連續微調版本（`:568-` 到 VPL027），legacy 一共 246 個 model key。VPL025 是第 25 版，`summary.json` 自己標 `legacy_contaminated_full_history`、`oos_claim: false`。
- 消融（`t13.py`）：
  - 照登記參數：205 筆，0.208R
  - 拿掉排除帶：233 筆，0.165R；被排除的 28 筆是 **−0.147R**，這個洞是專門挖掉輸家
  - 拿掉 % 風險窗：358 筆，0.130R；多出的 153 筆約 0R
  - **兩個都拿掉（核心邏輯）：410 筆，0.120R，t=4.0，每年都正**（2024 只有 0.03）
  - 核心參數 ±15–40% 擾動（min_drive 0.7／1.0、pullback 0.15／0.40、range_pos 0.65／0.80）：0.199–0.216R，高原很平
- 換算下來，兩個挖出來的濾網在樣本內貢獻約 0.09R，live 應該預期約 0.10R 或更低。另外它只做多，樣本期間 NQ 大漲，beta 也有貢獻（不過 2022 熊市仍有 +0.18～0.32R，是正面的跡象）。

**前瞻證據**（2026-08-25 起，約 16 個正常 session）：預期約 2.7 個訊號（201/1186 × 16），實際 4 個。成交 3 筆：09-02 +$33.78（強平，約 +0.11R）、09-10 −$213.22（強平）、09-11 −$129.22（強平），合計 −$308.66。09-16 第 4 個訊號下單失敗（U26，error code 9）。每筆都只有 1 口，風險約 $250–300。3 筆在統計上沒有任何資訊量（±1σ 內）。

**判定：Watch。** (1) 是唯一核心邏輯穩健、而且有合理經濟理由的策略；(2) 排除帶和 adjusted 百分比風險窗是挖出來的，期望值要砍半看待；(3) 一半交易是持有到收盤的 beta 曝險，而且目前 live 每筆風險只用到預算的 50–60%。建議拿掉排除帶，風險窗改用 ATR 單位或 raw 價重新事前登記，用前瞻資料來驗證。

### 2.2 volume_price_divergence.v1（15m，多空，2.0R，最多 12 根）

**訊號**（bundle `…/prompt-mnq-15m-volume-price-divergence/bundle/artifacts/builder/builder.py:23-42`）：前 4 根全部同向（全陽或全陰）；第 4 根的「每單位量的實體」(close−open)/volume 比第 1 根低 25% 以上（做空則反之，`:28,35-36`）；當根 K 棒實體 ≥ 35%、同向收盤，並突破前 4 根高點 + 0.1 × 平均區間。停損放在訊號棒的低點／高點，0.33% 下限。**沒有任何時段濾網**：22% 的交易在非 RTH（`t2`）。

**經濟邏輯**：名義上是 Wyckoff 式的「effort vs result」。但規則在量能效率**下降**時還要求**順勢突破**，敘事是「效率下降後的突破」，方向邏輯其實是矛盾的；本質上就是「連 4 根同向加突破」的動能追價。多單 40 筆 **+0.02R（t=0.12）**，空單 92 筆 **+0.33R（t=2.67）**，所以 edge 只來自空頭突破（高波動下跌延續），和「量價背離」的敘事無關。

**實作**：沒有前視；`prepare()` 遇到 bar 不連續或換 session 會清空狀態（`pure_ai_batch_170_primitives.py:49-55`）。volume 用 TopstepX 單一合約的量，研究用的是 Databento 當時的前月量；換月前後不同，但比值是在 4 根 bar 內計算，影響不大。

**統計**：132 筆，約 26 筆／年。2022 年 58 筆，平均只有 0.14R（t=0.88，正好是 discovery 窗）；2023–24 是 0.40R（25 筆），2025–26 是 0.28R（46 筆）。target 是從 5 個裡挑最好的 2.0R。plateau 只擾動 `divergence_fraction` ±10%（`plateau_cells.csv`），`breakout_fraction`／`min_body_fraction` 完全沒測。家族裡後來的 v2–v4（batch 296–298）mR 都只有約 0.20，v1 是最好的。參數都是整數或整數比（0.25／0.1／0.35），這是它比另外三個好的一點。raw-only 訊號 +0.28R，對下限的偽影最不敏感。DSR 在 N=100 時 0.35。

**前瞻**：08-25 起，預期約 1.8 筆，實際 1 筆：09-09 10:00 ET 進場，25 分鐘停損，−$411.44（約 −1R）。

**判定：Drop（勉強）。** (1) 多單沒有 edge，「背離」敘事不成立；(2) 計入真實試驗數後在統計上不顯著，發現期本身就弱；(3) 和 PLAS 高度重疊（25 筆同一根 K 棒進場、32 筆時間重疊），router 會讓它把 PLAS 擠掉。如果一定要保留一個突破型衛星，VPD（只做空，作為新的事前登記假說）是唯一的候補。

### 2.3 plasticity.close_plasticity_break.v2（15m，多空，2.0R，最多 12 根）

**訊號**（`…/prelive-r2-prompt-b-b760-r3/bundle/artifacts/builder/builder.py:32-58`，加上 `pure_ai_batch_580_primitives.py:35-50`）：12 根窗口。前 8 根裡至少 4 次「收盤創窗口新高，且超過前一根區間 × 0.06」；後 4 根陽線比例 ≥ 0.60、至少 3 根的實體比例 ≥ 0.18；當根收盤 > 12 根最高價 + 0.003 × 包絡寬度，實體 ≥ 0.075。停損放訊號棒另一端，0.33% 下限。

**經濟邏輯**：「plasticity」只是把「3 小時趨勢延續後突破新高或新低」換了一個名字，純粹的 Donchian 式動能。

**參數過度擬合的證據**（`t14.py`）：`min_body_fraction=0.075` 改成 1e-9，訊號**完全一樣**；`direction_floor` 在 4 根窗口下 0.51～0.74 都等於「3/4」，**完全一樣**；`breakout_fraction=0.003` 只影響 1 個訊號。名目上 6 個參數，實際有作用的只有 3 個，看起來像多參數模型，實際上是假的。

**統計**：112 筆。多單 38 筆 **−0.01R**，空單 74 筆 **+0.40R（t=3.0）**；非 RTH 31 筆 **−0.14R**，RTH 0.41R。temporal fold 2（2022-09～2023-12）只有 0.05R。raw-only 訊號 **−0.12R（n=59）**；把 raw 價下限的母體合起來，期望值約剩 0.10R。DSR 在 N=100 時 0.44。

**前瞻**：約 08-31 起，預期約 1.1 筆，實際 0 筆（可能有被 router 擋掉，但無法驗證，見 1.5-5）。

**判定：Drop。** (1) 一半參數是空轉，敘事是重新命名；(2) 多單與非 RTH 都沒有 edge，而且 edge 依賴 adjusted 價下限造成的選樣（raw-only 是負的）；(3) 和 VPD／PARA 高度重疊，在單槽下邊際價值很低。

### 2.4 week_open_swing_spacing.v5（5m，多空，1.5R，最多 12 根 = 1 小時）

**訊號**（`…/prelive-r2-prompt-a-b574-r1/bundle/artifacts/builder/builder.py:17-48`，加上 `pure_ai_batch_427_common.py:48-66`）：10 根窗口，分數 = 後 5 根「spacing」減前 5 根「spacing」。spacing 是同向的 higher-high／higher-low 步長 ÷ 區間 × phase·|phase| × (1 + run/len) 的平均（`:39-41`）。|score| ≥ 0.09、當根實體 ≥ 58%、收盤突破 10 根包絡 + 0.11 × 當根區間時進場。停損放訊號棒另一端；0.33% 下限由執行層套用。
- **`item.ts_event.weekday() > 2` 就跳過（`:27`）**：用的是 **UTC** 星期幾，所以只有星期一～三（UTC）的 bar 會計分。重播結果：NY 時間的訊號分布在週日晚上、週一、二、三，**週四和週五一筆都沒有**。這是日曆挖掘，沒有任何經濟理由（"week open" 只是名字）。

**經濟邏輯**：沒有。公式的係數（phase 平方、persistence 權重）是任意的；核心仍然是「趨勢加速後突破」。

**實作與可行性**：5m bar 要求收盤到另一端 ≥ 0.33%（約 96 點），是非常罕見的極端 K 棒，最多持有只有 1 小時。21% 的交易在非 RTH，8 點 ET 經濟數據發布的時段有 8 筆，這種時候的停損滑價很可能超過 2 tick。

**統計**：163 筆。重播（`t11.py`、`t12.py`）顯示 builder 共發出 **4,337 個可交易訊號，平均 −0.11R（t=−6.7）**；過得了 adjusted 下限的 181 筆是 +0.15R；raw-only 83 筆 −0.04R。也就是說「alpha」全部來自「adjusted 價 0.33% 下限」這個波動濾網，加上抽樣雜訊。2023 年 −0.02R。前一個 temporal fold 只有 0.02R。DSR 在 N=100 時 0.47。這是家族第 5 版，v3、v4 也進過 validation。

**前瞻**：約 08-31 起，預期約 1.7 筆，實際成交 1 筆：09-01 04:10 ET 進場，持有到上限出場，+$470.56（約 +1R）。另外 **61 個訊號被 `stop_below_floor` 拒絕**（events.jsonl sequence 30–224），佔原始訊號的 98%，和重播的比例吻合。

**判定：Drop。** (1) UTC 星期濾網加上家族第 5 版，是典型的迭代挖掘；(2) 不設下限時是明顯負期望（t=−6.7），edge 只存在於 adjusted 價下限篩出來的 4%，而 live 的 raw 下限母體是負的；(3) 5m、1 小時持有、夜盤與數據時段的極端 K 棒，在實盤成交上最脆弱。

### 2.5 paradox.ohlc_contradiction_resolution.v3（15m，名義多空，1.5R，最多 12 根，冷卻 10 根）

**訊號**（`…/prelive-r3-prompt-b-b919-r1/bundle/artifacts/builder/builder.py:26-38`，加上 `pure_ai_batch_919_primitives.py:55-83`）：16 根窗口。對最近 10 根，每根計算 value = body·endpoint + endpoint/3 + (body−endpoint)/4（endpoint = 2×收盤位置 − 1）。分數取時間加權平均，做多要求分數 ≥ 0.28、至少 8 根 value > 0，而且前一根收在區間 78% 以上；當根收盤 > 16 根最高價 + 0.0084 × 包絡。停損放訊號棒低點，0.33% 下限；發出訊號後冷卻 10 根。

**數學 bug（關鍵）**：把 (收盤位置, 開盤位置) 掃過 [0,1]²，value 的**最小值是 −0.1675**（`t2.py`）。所以「score ≤ −0.28」**永遠不可能成立，空單是死碼**：108 筆全部是多單。更糟的是 body·endpoint 在強陰線時是正的：收在下 30%、開在上 30% 的陰線，**100% 會得到正的 value**。所以這個「方向分數」其實是一個「K 棒果斷度」分數，不分多空。實際上的策略是：**最近有一串果斷的大 K 棒（不論方向）、前一根收在高位，然後突破 4 小時新高就做多**。名字叫「OHLC 矛盾的解決」，實際只是一個在牛市中只做多的突破。

**參數**：0.28／0.78／0.0084／0.115 都是很細的小數。`breakout_fraction` 改成 1e-9 只多 4 個訊號，`min_body` 只多 1 個（`t14.py`），看起來是為了剔除少數幾筆交易而微調的。

**統計**：108 筆。2022 年 0.32R（43 筆）、2023 年 0.05R、2024 年 0.21R、2025 年 0.51R、2021 年 −0.65R（3 筆）。validation 窗 2023–24：23 筆，0.12R，**t=0.47**。raw-only **−0.01R（n=49）**。target 是挑的 1.5R（2.0R 時 MDD 25.9%，沒過）。DSR 在 N=100 時 0.53。

**前瞻**：約 08-31 起，預期約 1.1 筆，實際 0 筆。

**判定：Drop。** (1) 公式 bug 讓它變成只做多，而且語意和敘事完全不符，說明產生與審查流程都沒有人真正讀過程式；(2) validation 窗不顯著，edge 也依賴 adjusted 價下限；(3) 本質上是牛市 beta 加突破，和 VPL025 的多頭曝險重疊（同 session 同向 11 次、時間重疊 7 次）。

---

## 3. 組合層面評估

### 3.1 重疊與相關（`t3.py`；VPL025 用 2021-07～2026-06 的診斷交易）

| 配對 | 同 session 同向 | 時間重疊 | 同一根 K 棒進場 |
|---|---|---|---|
| VPD–PLAS | 60 | 32 | **25** |
| PLAS–PARA | 26 | 16 | 13 |
| VPD–PARA | 21 | 12 | 7 |
| VPD–WOSS | 56 | 13 | 1 |
| VPL–PARA | 11 | 7 | 0 |
| VPL–其他 | 3–7 | 1–2 | 0 |

日報酬相關性普遍很低（≤0.11），只有 VPD–PLAS 是 0.29。不過四個 v2 策略共享同一個結構性曝險：高波動環境下的大 K 棒突破，停損放訊號棒另一端。它們會同時在高波動期活躍（2022 約佔四成），在低波動期同時沉默。這是**同一個 regime 的押注**，不是四個獨立的 alpha。

### 3.2 單槽 router 的選樣效應
- `router.py:29-47`：同一根 bar 同時有訊號時選 rank 最低的；平時是先到先得，帳戶全域（MNQ 和 MCL 共用）只有一個槽。
- 只有 MNQ 五個策略的歷史模擬（`t3.py`）：總共 716 筆，成交 622 筆（0.221R），**被擋的 94 筆平均 0.316R**，比成交的還好。被擋的 PLAS 35 筆是 0.44R，被擋的 VPD 14 筆是 0.58R。多個策略同時確認的高品質日子，正是單槽最容易捨棄的情況。
- 加上 MCL：MCL 策略集中在 9:00–12:00 ET，VPL025 抱單時間長（11:00 到 15:45），v2 策略集中在 9:30–10:30。所以每個策略在前瞻期實際成交的樣本，都是依照「當時有沒有別的策略先進場」篩過的非隨機子集。再加上 router 不記錄被擋的是誰，事後也無法修正。
- 單一策略要達到 t=2 地檢定 0.2R 的 edge（R 標準差約 1），需要約 100 筆。依目前的頻率（每年 22–40 筆，還要再被單槽削減），**每個策略要 3–5 年**。前瞻測試在合理時間內無法驗證單一策略，只能做組合層級的「有沒有明顯崩壞」檢查。

### 3.3 前瞻總結（events.jsonl，2026-08-25～09-16，之後服務停擺）

| 策略 | 上線 | 預期訊號數 | 實際 | 成交與損益 |
|---|---|---|---|---|
| VPL025 | 08-25 | 約 2.7 | 4 | 3 筆：+33.78／−213.22／−129.22；第 4 筆下單失敗 |
| VPD | 08-25 | 約 1.8 | 1 | −411.44（停損） |
| PLAS | 約 08-31 | 約 1.1 | 0 | — |
| WOSS | 約 08-31 | 約 1.7 | 1 + 61 個被下限拒絕 | +470.56（持有到上限） |
| PARA | 約 08-31 | 約 1.1 | 0 | — |
| **合計** | | | | **5 筆，−$249.54（約 −0.5～−1R）**，都在 ±1σ 內，**沒有資訊量** |

（上線日依 `git log -- config/strategies.v1.json` 和事件推斷：PLAS／WOSS／PARA 在 08-30／31 才出現在運行集合裡，事件裡第一筆 WOSS 拒絕是 08-31 00:35 UTC。）audit 只到 09-08，events 也沒有記錄每筆的初始風險，所以無法精確換算 R。

### 3.4 最可能在 live 失敗的地方（依可能性排序）
1. **WOSS**：5m 極端 K 棒、夜盤、UTC 星期濾網、edge 完全來自 adjusted 價下限。
2. **PLAS／PARA**：raw 價下限母體在歷史上是零或負期望；PARA 只做多，熊市時會連續被停損。
3. **VPD**：多單沒有 edge，平白稀釋期望值。
4. **作業風險**：沒有換月處理（09-16 失敗）、假日 session、bracket 以成交價為基準、router 沒記錄被擋的策略，加上從 09-16 起停擺（到 10-11 已經損失約 18 個交易日的前瞻樣本）。
5. **VPL025**：失敗模式比較溫和，主要是期望值從 0.2R 回落到 0.1R 左右，加上強勢多頭日不再延續（regime 改變）。

---

## 4. 建議（依優先順序）
1. MNQ 只保留 VPL025（Watch），VPD 最多列為「只做空的新假說」從零開始前瞻；PLAS、WOSS、PARA 下架。不要再用同一批歷史資料「修」這些策略：任何修改都是新的試驗，只能用前瞻資料評估。
2. 事前登記組合層級的停損規則：例如 VPL025 累積 30 筆前瞻交易時，mean R < 0 就停用；或改用 SPRT 序貫檢定。不要等到單一策略「顯著」。
3. 修 adapter：每個 session 重新檢查 active contract，對齊 TV 換月日（交割週星期一傍晚）；排除假日與半日盤；router 要記錄每個被擋訊號的 strategy_id 和計畫內容，並對所有訊號做影子模擬損益，消除單槽造成的選樣偏誤；events 要記錄計畫風險、停損、目標，才能算 R；做一次 MNQ 歷史訊號 parity 驗證（TopstepX bar 對研究 bar）。
4. 研究框架：所有百分比門檻（0.33% 下限、VPL025 風險窗）改用 ATR 或 tick 單位，或至少用 raw 價計算，避免 adjusted 價把早期歷史的門檻放大 1.2–1.3 倍；DSR／BH 的試驗數要用 Prompt Lab 真實的 attempt 數（至少要用進 validation 的數量）；修正 `span_years`，從 strict 起始日起算。

---

## 附錄 A：關鍵檔案
- 策略設定：`factor_minier_topstepx_paper/config/strategies.v1.json`（運行集合的演變見 `git log`：0d08a67 → fcc9520 的 16 個策略 → b79f2dc 的 10 個策略）
- VPL025：`factor_minier/tools/research_scans/MNQ/15m/legacy_revalidation_v1/vpl025_builder.py`；`factor_minier/research/proposals/MNQ/15m/legacy_revalidation_v1/registrations/vpl025.registration.json`；`factor_minier/research/results/MNQ/15m/legacy-diagnostics/c555c814…/{summary.json,config.json,base/trades.csv}`；`factor_minier/tools/research_scans/MNQ/15m/run_mnq15_research.py:568-`（VPL001–027）；`factor_minier/research/MNQ/EXPERIMENT_LEDGER.jsonl`（campaign MNQ-15m-20260711-legacy-vpl025-c01：archived、diagnostic-only）
- v2 bundle：`factor_minier_strategy_validation/runs/{prompt-first-batch-20260824/prompt-mnq-15m-volume-price-divergence, prelive-round-20260830-v1/prelive-r2-prompt-b-b760-r3, prelive-round-20260830-v1/prelive-r2-prompt-a-b574-r1, new-candidates-20260901-v1/prelive-r3-prompt-b-b919-r1}/{bundle/artifacts/*, qualification/*}`
- Vendored primitives：`factor_minier_topstepx_paper/vendor/factor_product/factor_minier/factors/pure_ai_batch_{170,580,427,192,919}_*.py`
- Adapter：`src/fm_topstepx_paper/{execution.py,router.py,service.py,market.py,client.py,strategy.py}`
- 前瞻：`runtime/events.jsonl`（226 筆）、`runtime/audits/practice-2026-08-25..09-08.json`、`runtime/state.json`、`runtime/incidents/*.json`、`runtime/shadow/live-bars.jsonl`

## 附錄 B：獨立重算腳本（`analysis_scripts/`）
- `trades.py`／`t2.py`：baseline 交易依方向、時段、年度分解；PARA value 下界掃描
- `t3.py`：重疊、日相關、MNQ 單槽模擬
- `t4.py`：adjusted/raw 比值、目前價位下的口數可行性
- `t5.py`：VPL025 對午後漂移的基準
- `t6.py`／`t7.py`：分窗口統計、DSR 重算
- `t8.py`：通用大 K 棒突破基準
- `t9.py`／`t10.py`：VPD／PLAS／PARA 用 vendored builder 在 adjusted 與 raw 價上重播，並模擬 raw-only 訊號
- `t11.py`／`t12.py`：WOSS 5m 重播與下限分層
- `t13.py`：VPL025 消融與敏感度
- `t14.py`：PLAS／PARA 空轉參數測試
