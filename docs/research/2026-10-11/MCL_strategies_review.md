# Factor Minier — MCL 五策略審查報告（TopstepX Practice 前測組）

審查日：2026-10-11　審查範圍：`RVM2305`、`ECF7304`、`EVL7205`、`mcl.volume_pulse_followthrough.v2`（下稱 VP）、`mechanics.lever_arm_release.v1`（下稱 LA）
審查方式：全程唯讀；只在 `/home/test/Codex/claude_quant_audit/strategy_review_20261011/` 內寫檔；未啟停任何服務、未呼叫 broker API。

---

## 0. 結論摘要

| 策略 | 判定 | 最主要理由（細節見各節） |
|---|---|---|
| RVM2305 | **Drop** | 系統自己的 translation gate 判定 `NON_ADMISSIBLE_TRANSLATION_BLOCKED`；換成 live 實際看到的原始價後，訊號 Jaccard 只剩 0.126，2024–2026 轉為負期望；由 4 個彼此不相干、從 quantile bucket 挖出來的方框 OR 起來；前測 2 筆都打到停損 |
| ECF7304 | **Watch（只做影子觀察，不下單）** | 五支裡唯一換原始價後仍穩的（Jaccard 0.85，raw t≈2.8），effort 也有單調的劑量反應；但門檻是全樣本 quintile 邊界，沒有真正的 OOS，挖掘規模一扣除就不顯著；live floor 跟回測不一致 |
| EVL7205 | **Drop**（併入 ECF 家族觀察） | 跟 ECF 共用「低 effort 時段做多」這個 regime（EVL 有 56% 的 session 同時有 ECF 多單訊號）；raw t≈1.7，2025 為負；參數鄰域一動就失效（vol band 換成 [1.2,2.2] → +0.007R） |
| VP v2 | **Watch（只做影子觀察，接近 Drop）** | 自家 qualification 結論是 `INSUFFICIENT_EVIDENCE`、attempt_count=1、DSR 沒有做 deflation；回測只用 1057 個「乾淨」session，被排除的 session 是負的；live-like 重建後 edge 集中在 2022；對成本敏感，而且六成以上的交易在夜盤 |
| LA v1 | **Drop** | `_width()` 把下限寫死成 1.0 價格單位，在 MCL 上等於所有比值都變成絕對美元，策略實際上是在挑波動 regime（2022+2026 佔 83/113 筆）；plateau 只測了不會綁住的參數；被排除的 session 是負的；同樣是 `INSUFFICIENT_EVIDENCE` |

**整體判斷：五支都達不到 Keep。** 建議全數撤銷 order-eligible，只留 ECF/VP 做影子觀察，並事先寫好停損準則。前測（2026-08-25..09-16）中這五支一共成交 8 筆，淨 **−2,415.82 USD（約 −5.1R）**，佔全組 10 支策略總虧損 −2,768.70 的 87%。

---

## 1. 資料來源、重現方式、可信度

### 1.1 前一位審查者的半成品：已驗證後沿用
- `scripts/replicate_legacy.py`：把 15m 的 RVM/ECF/EVL 各在三種價格尺度上重跑 —— adj（原回測）、raw（= adj − `tv_official_badj_offset`，等同 live 看到的現月合約價）、ratio（比例調整）。執行模型照 `research_core/execution.py`：下一根 open 進場、1 tick 滑價/邊、$1/邊、stop-first、15:45 ET 平倉、整數 floor qty、$500 風險。
  - **對帳結果**：adj + 0.75% floor 重現出 RVM 191 筆 / avgR 0.221 / PnL 18,598，官方 shared-core-v2 是 191 筆 / 0.224 / 19,002；ECF 重現 192 筆 / 0.146，官方 193 筆 / 0.144（`research/results/MCL/15m/legacy-diagnostics/mcl15-main-shared-core-v2/2e3e2270…/summary.json` per_model）。原始事件數 RVM 474 / ECF 482 / EVL 154，與授權檔 `evidence/mcl-practice-forward-v1/authorization.json` 的 `strategies` 欄位完全一致。**重現可信。**
- `replicate_volume_pulse.py`：加上 session calendar 過濾後得到 195 筆，與 bundle 的 `baseline-trades.csv` 195 筆一致（PnL 19,442 對 20,414，差約 5%，來源是捨入細節）；原始訊號 300 筆，與授權檔一致。
- `replicate_lever_arm.py`：calendar 內 113 筆，與 bundle baseline 113 筆一致（PnL 12,429 對 12,734）；原始訊號 134 筆，與授權檔一致。
- `benchmark_legacy.py`、`overlap_sensitivity.py`：用相同出場幾何做的無條件基準、重疊度與門檻敏感度。輸出已沿用。
- `cost_sens.py`、`acc_stats.py` 沒有留下輸出，所以未採用；需要的成本分析改由下面的新腳本補做。

### 1.2 本次新增（`scripts/mcl_v2/`）
- `vp_cal.py` → `vp_cal_out.json`：VP 的 calendar 對帳、被排除 session 的績效、RTH 與夜盤拆分、qty 分佈、成本敏感度。
- `legacy_extra.py` → `legacy_extra_out.json`：legacy 三支的成本敏感度、EIA 時窗、roll/假日 session、星期與小時分佈、集中度。
- `forward_boot.py` → `forward_boot_out.json`：前測結果相對於回測分佈的 bootstrap。
- 全部使用 15m/5m CSV 並以 `usecols` 讀取，沒有讀 1m 檔，執行時設了 `PYTHONDONTWRITEBYTECODE=1`。

### 1.3 程序上的附註
- 前一位審查者 import builder 時，在受保護目錄裡產生了 `/home/test/Codex/factor_minier/tools/research_scans/MCL/15m/legacy_revalidation_v1/builders/__pycache__/`（mtime 2026-10-11 12:49）。這已經在允許寫入的範圍之外，但依規定我不能刪檔，所以只在此通報。builder 本體的 sha256 已重算，與 config 一致（RVM `8765a11c…`、ECF `f9114a83…`、EVL `f73e11bc…`）。
- 本次 import `replicate_volume_pulse.py` 時，同目錄的 `replicate_volume_pulse_out.json` 被同一份程式以同一份資料重寫了一次，內容相同。

### 1.4 價格尺度的基本事實（決定性背景）
`segment_offsets.csv` 的 offset 從 −42.84（2021）逐步收斂到 0（2026-06）。各年 adj/raw 中位數比例與「0.75% adj floor 換算成 raw 的實際門檻」：

| 年 | adj 中位 | raw 中位 | adj/raw | 0.75% adj floor → raw % | 0.45% adj floor → raw % |
|---|---|---|---|---|---|
| 2021 | 30.74 | 72.26 | 0.426 | 0.32% | 0.19% |
| 2022 | 62.35 | 91.73 | 0.683 | 0.51% | 0.31% |
| 2023 | 52.26 | 77.14 | 0.676 | 0.51% | 0.30% |
| 2024 | 54.74 | 76.12 | 0.732 | 0.55% | 0.33% |
| 2025 | 52.22 | 63.59 | 0.812 | 0.61% | 0.37% |
| 2026 | 82.34 | 87.93 | 0.912 | 0.68% | 0.41% |

因此任何「除以絕對價格」的特徵或 floor，回測裡的實際門檻都是隨時間漂移的；live 則固定是 raw 0.5%（`src/fm_topstepx_paper/execution.py:40-42`）。

---

## 2. 逐策略審查

### 2.1 RVM2305（rank 20，Main，15m，target 2.0R，hold 24）
設定：`config/strategies.v1.json:47-63`；builder：`…/builders/RVM2305.py`

**(1) 白話規則**（`RVM2305.py:241-272, 275-301`）
- 時間：signal bar 起始時間 09:00–13:45 ET（`540<=minute<840`），且 RTH 已走完 ≥4 根，所以第一根可用的是 09:45 那根（10:00 收）。下一根 open 進場，15:45 ET 強制平倉。
- 四條規則取 OR：
  - L1：陽線；20 根 range/close ∈ [2.48%, 3.21%]；ATR14/close ∈ [0.679%, 0.866%]；40 根動能 ∈ [+1.94%, +6.16%]；close_pos ≥ 0.35。
  - L2：range20 同上；RTH session 位置 ∈ [0.652, 0.841]；量比 ∈ [1.5, 2.2]；close_pos ≥ 0.35。
  - S1：陰線；前一日 range 比 ∈ [0.917, 1.05]；range20 ∈ [2.47%, 3.18%]；mom40 ∈ [0.77%, 2.05%]；close_pos ≤ 0.72。
  - S2：前一日 range 比 ∈ [1.054, 1.313]；mom40 ∈ [2.05%, 8.67%]；量比 ∈ [0.178, 0.647]；close_pos ≤ 0.72。
- 停損：多單 = 16 根低點 − 0.1 ATR，空單對稱；另限制風險 ≤ 6%。目標 2R。
- 實際出場分佈（adj）：force_flat 79%、stop 14%、target 6%。換句話說，它幾乎就是「進場後抱到 15:45」。

**(2) 經濟邏輯**
四個方框沒有一個共同的故事：L1/L2 是趨勢延續，S2 是量縮後的衰竭反轉。門檻帶有 3–4 位有效數字（0.0248/0.0321/0.00679/0.00866），恰好對應 `run_mcl_session_breadth_scan.py` 的 18 個特徵（`:48-69`，含 `range_20_pct`、`mom_40`、`atr_pct`、`prev_range_ratio`、`session_pos`、`vol_ratio`、`close_pos`），經 5 分位 `qcut`（`:162`）並做最多 3 特徵組合（`:205, :228-235`）後挑出的 bucket 邊界。這是典型的資料挖掘，原油本身沒有理由支撐這些門檻。原始報告也寫「Retrieve found VRM as a near-miss」（`research/results/MCL/15m/mcl15_rvm_range_vol_momentum_recheck_2026-07-04_v1_stop075p/report.md`）。

**(3) 實作正確性**
- 未來函數：未發現。特徵只用已完成的 bar，`history` 在算完特徵後才 append（`:215`），low16/high16 不含當根。
- **價格尺度：致命問題。** range20、atr_pct、mom40 全都除以絕對 adj 價格（`:162, :165-166, :223`）。系統自己的診斷已經判定不合格：`summary.json:3` 的 `admission_blocker` 說公式「not invariant to an additive price translation and therefore fail the mandatory builder gate」；`:305` 的 status 是 `NON_ADMISSIBLE_TRANSLATION_BLOCKED`；full-history 平移 +100 測試中，RVM 原本 479 個事件跟平移後**共同事件 0 個**。授權檔再以「`arbitrary_translation_invariance_required=false`」豁免了這一關（`authorization.json:207-208`）。
- 重跑結果：adj 474 個訊號對 raw 240 個，共同只有 80 個（Jaccard 0.126）。**live 跑的根本是另一支策略。**
- 舊版的 max-trades-per-day / cooldown 在 revalidation 時被拿掉（`summary.json:88`），所以 RVM 同一天可以連續進場。9/14 就是 RVM 連續兩次停損。
- Floor：回測是 0.75% × adj close，live 是 0.5% × raw。以 RVM 來說，avgR 在 0.75% 與 0.5% 下差不多（0.221 對 0.216），所以 floor 不是它的主要篩選器，**價格比例特徵才是。**
- 成本：每邊多 1 tick，avgR 0.221 → 0.199；多 2 tick → 0.178（qty 中位 4、停損中位 $1.07）。成本不是主要問題。
- 同根 K 棒 stop/target 碰撞：stop-first，屬保守設定。

**(4) 穩健性**

| 尺度 / floor | 筆數 | avgR | t | 2024-01~2025-03 | 2025-04~ | 2026 |
|---|---|---|---|---|---|---|
| adj / 0.75%（原回測） | 191 | 0.221 | 3.71 | +0.175 (34) | +0.301 (30) | +0.154 (18) |
| raw / 0.5%（≈live） | 111 | 0.113 | 1.33 | **−0.220 (14)** | **−0.147 (29)** | **−0.241 (21)** |
| raw / 0.75% | 100 | 0.063 | 0.79 | −0.366 | −0.182 | −0.279 |

- 參數約 22 個門檻，另有 lookback、buffer、R 等結構參數。原始報告測了 R 0.8–2.0 共 5 個值和 3 種 floor（`stop045p_validation`/`stop060p_plateau`/`stop075p`）。registration 的 `target_grid` 只留下被選中的那一個（`rvm2305.registration.json:34`）。
- 集中度：扣掉最好的一年（2023）後 sumR 從 42.2 降到 24.7；扣掉前 10 筆交易後剩 22.1。
- 樣本窗：registration 寫的 discovery/validation/confirmation（`rvm2305.registration.json:20-33`）是 2026-07-04 用全史資料（`…_20260630` bars）發現之後才劃分的，**不是 OOS**。

**(5) 前測**（`runtime/events.jsonl`）
- seq 180/182/188：09-14 進場 104.28，停損 −438.04。
- seq 190/192/198：同日再進 103.76，停損 −396.04。
- 另有 stop_below_floor 拒單 1 筆（events），audit 中 8/27 有 2 筆（`runtime/audits/practice-2026-08-27.json`）。
- 合計 −834.08 USD，2/2 停損。回測的停損率只有 14.7%。

**(6) 判定：Drop。**
理由：① 自家 gate 已判不合格，卻被行政豁免；② 在 live 尺度下等於另一支策略，且近兩年半為負；③ 純屬方框挖掘；④ 沒有每日次數上限，造成同日連虧。

---

### 2.2 ECF7304（rank 30，Main，15m，1.5R，hold 24）
設定：`config/strategies.v1.json:64-80`；builder：`…/builders/ECF7304.py`

**(1) 白話規則**（`ECF7304.py:140-164`）
- 只做多。時間窗與 RVM 相同（09:45–13:45 ET 的 bar）。
- 條件：當根 close 落在自身區間最下方 19.3%（close_pos ≤ 0.193）；當日 RTH 累積「effort」（以量加權的 |實體|/區間）∈ [0.146, 0.4012]，也就是到目前為止的盤是小實體、雙向拉扯；ATR14/close ∈ [0.2%, 0.87%]。
- 停損 = 16 根低點 − 0.1 ATR；目標 1.5R；最長 24 根；15:45 平倉。
- 出場分佈（adj）：force_flat 55%、stop 22%、target 18%。

**(2) 經濟邏輯**
「在雙邊震盪、沒有方向性努力的時段，一根收在最低點的 K 棒比較可能是流動性沖刷，不是趨勢起點」——這是短線反轉 / 流動性提供的合理微結構假說，與原油的特殊性關係不大。實證上：
- 同一組出場、無條件的 RTH 做多：15,756 筆，−0.046R；只加 close_pos ≤ 0.193：−0.042R；再加 effort band：361 筆，+0.078R；再加 ATR band：337 筆，+0.094R（`benchmark_legacy_out.json`）。**edge 完全來自 effort 濾網。**
- effort 有單調的劑量反應（簡化重建、slot-gated，`overlap_sensitivity_out.json`）：effort ≤ 0.30 → +0.50R（27 筆）；≤ 0.35 → +0.19R（105）；≤ 0.4012 → +0.14R（240）；≤ 0.45 → +0.02R（490）；≤ 0.50 → −0.01R；≤ 0.60 → −0.06R。單調是好跡象，但也代表 edge 只存在於最低約 20% effort 的 session。0.4012 ≈ effort 的第 20 百分位（實測 P10=0.361、P25=0.416），正好是 5 分位 bucket 的邊界。
- 下界 0.146 實際上沒有綁住任何東西（≥0.0/0.1/0.146 結果相同），ATR band 也接近不起作用。所以有效參數大約只有 2 個（close_pos、effort 上界），這對穩健性是加分。

**(3) 實作正確性**
- 未來函數：未發現。
- 價格尺度：只有 atr_pct 一個比例特徵，而且帶寬很寬。adj 對 raw 的 Jaccard 0.85，raw 下績效反而較好。系統的平移測試中 ECF 也被判 BLOCKED（平移 +100 後 481 個事件只剩共同 184 個，`summary.json` translation_stress），但那是極端平移；在實際的 offset 範圍內影響有限。
- Floor：回測 0.75% adj 擋掉 171/482 個事件，影響很大。live 改成 0.5% raw，會接受回測時拒絕的窄停損單。實例：9/7 的 ECF intent 停損 51 tick，對 92.49 只有 0.55%（events seq 117）。0.5% raw 版回測為 229 筆、+0.165R，並未變差，但 live 的交易集合確實跟回測不同。
- 成本：每邊多 1 tick，avgR 0.146 → 0.117；多 2 tick → 0.089（qty 中位 6）。屬中度敏感。
- live 部位計算用 $1 來回手續費（`execution.py:15`），回測用 $1/邊。差距小，但兩者不一致。

**(4) 穩健性**

| 尺度 / floor | 筆數 | avgR | t | 2021-09~2023 | 2024~2025-03 | 2025-04~ |
|---|---|---|---|---|---|---|
| adj / 0.75% | 192 | 0.146 | 2.32 | +0.068 (81) | +0.263 (47) | +0.172 (56) |
| raw / 0.5%（≈live） | 229 | 0.165 | 2.81 | +0.141 (105) | +0.221 (51) | +0.175 (66) |
| raw / 0.75% | 172 | 0.203 | 3.28 | +0.156 | +0.325 | +0.197 |

- 年度（raw/0.5%）全部為正，但 2022（0.087）與 2023（0.116）偏弱；星期四 −0.03R、星期五 +0.08R 也弱。
- 集中度：扣掉最佳年（2024）後 sumR 從 28.0 降到 16.7；扣掉前 10 筆後剩 12.9。
- 多重檢定：family 內有 5 個變體（ECF7301–7305）× 5 個 R × 3 種 floor，上游還有約 20 萬格的 bucket 掃描。t≈2.3–2.8 遠低於 N≥1000 時的期望最大值 3.24（見 §4.2）。

**(5) 前測**
- seq 3/5/8：08-25 多 7 口，82.37，停損 81.69（出場滑 4 tick，audit 08-25），−483.14。
- seq 106/108/113：09-07（**Labor Day 假日盤**）多 3 口，92.65，broker_exit −24.06。
- seq 114-117：同日下一單遇 ApiError「instrument is not in an active trading status」，未成交。
- 拒單：stop_below_floor 2 筆（09-02、09-03）。另外 8/27 有 1 筆 missing_local_order（服務漏單）。
- 合計 −507.20 USD。

**(6) 判定：Watch（只做影子觀察）。**
理由：① 五支裡唯一換到 raw 尺度仍站得住的，effort 也有劑量反應；② 但門檻是全樣本 quintile 邊界，沒有真正的 OOS，扣除挖掘規模後不顯著；③ live floor（0.5% raw）與回測不一致；④ 假日 / roll 日沒有排除。
恢復下單前要做到：用 raw 尺度、live floor、全部 session 重新回測；累積至少 40–60 筆真實前測。停損準則建議：前 40 筆 avgR < 0，或累計 ≤ −6R，就 Drop。

---

### 2.3 EVL7205（rank 130，Satellite，15m，1.5R，hold 96）
設定：`config/strategies.v1.json:81-97`；builder：`…/builders/EVL7205.py`

**(1) 白話規則**（`EVL7205.py:179-219`）
- 只做多；每個 session 只做 1 次，訊號之間冷卻 16 根。
- 時間：bar 起始 09:45–14:15 ET（`540<=m<870`，RTH ≥4 根）。
- 條件：當日 effort ∈ [0.1077, 0.4011]（與 ECF 幾乎同一個上界）；RTH session 位置 ∈ [0.416, 0.651]（區間中段）；當根量 ÷ 40 根均量（含當根）∈ [1.491, 2.19]。
- 停損 = min(16 根低點 − 0.1 ATR, close × (1 − 0.75%))，而且 builder 會拒絕風險 < 0.75% 的訊號（`:196-210`）。這個 0.75% 是乘在 live 收盤價上的。
- 目標 1.5R。hold 96 沒有實際作用，15:45 一定先平倉。

**(2) 經濟邏輯**
「低 effort 的盤中，區間中段出現放量 → 被動買盤吸收 → 往上」。假說偏弱，也說不出為什麼只做多：同樣出場下無條件做多是負期望，crude 並沒有盤中的結構性多頭偏差。edge 有 26.4R/29.4R 集中在 10:00–10:59 ET 的訊號（76 筆），呼應 10:00 的經濟數據、週三 10:30 的 EIA 與開盤後的放量，但規則本身並沒有把這件事寫進去。
**與 ECF 是不是同一筆交易？** 同根 K 棒只重疊 15 次，但同一 session、同方向的重疊有 87 次，等於 EVL 154 個 session 中有 56%（ECF 262 個 session 的 33%）。兩支共用「effort ≤ 0.401 的低努力盤做多」這個 regime，只是觸發點不同（收在最低點 vs. 中段放量）。**本質上是同一個 regime 押注。**

**(3) 實作正確性**
- 未來函數：未發現。量比的分母含當根，但當根已收盤，可接受。
- 價格尺度：raw 對 adj 的 Jaccard 0.683；0.75% floor 在早期 adj 價格下，等於 raw 只要 0.32%。
- 每日 1 次、冷卻這兩條規則在回測與 live 都由 builder 自行管理，行為一致。

**(4) 穩健性**

| 尺度 | 筆數 | avgR | t | 2025 | 2025-04~ |
|---|---|---|---|---|---|
| adj / 0.75% | 153 | 0.192 | 2.47 | +0.168 | +0.373 (30) |
| raw / 0.5% | 127 | 0.141 | 1.71 | **−0.171** | +0.189 (26, t 1.03) |

- 鄰域敏感度（無每日 1 次 / 冷卻的簡化版，`overlap_sensitivity_out.json`）：
  - 選定的 band：183 筆，+0.112R。
  - 量比 [1.2, 2.2]：+0.007R。
  - session 位置放寬到 [0, 1]：+0.066R。
  - 量比 [1.8, 2.5]：+0.232R（147 筆）。
  - 結論：edge 依賴特定的量比帶與每日 1 次規則（加上後從 +0.11 升到 +0.19），沒有 plateau。
- family 內有 10 個變體 × 5 個 R；原始報告中 R1.5 正好是 R 網格裡最好的那個（0.223 對 R2.0 的 0.197）。
- 集中度：扣掉最佳年（2022）後 sumR 從 29.4 降到 19.2；扣掉前 10 筆後剩 14.3。

**(5) 前測**
- seq 139/141/147：09-09 多單 96.25，32 分鐘後停損，−430.10。

**(6) 判定：Drop（併入 ECF 家族觀察）。**
理由：① 與 ECF 是同一個 regime，放在 single-slot 下只會搶同一批機會；② raw 證據較弱（t 1.7，2025 為負）；③ 參數鄰域脆弱。

---

### 2.4 mcl.volume_pulse_followthrough.v2（rank 160，Satellite，5m，1.5R，hold 12）
設定：`config/strategies.v1.json:119-141`；builder：`…/prompt-mcl-5m-volume-pulse-followthrough/bundle/artifacts/builder/builder.py:17-32`；live adapter：`src/fm_topstepx_paper/strategy.py:198-282`

**(1) 白話規則**
- 在連續的 8 根 5m 歷史中，最後一根（pulse）的量 ≥ 前 7 根均量 × 4。
- 當根實體 ≥ 區間的 40%，而且收盤突破 pulse 的高點（或低點）再加 0.3 × 8 根平均區間，方向與 pulse 實體相同 → 順勢進場。
- 停損放在當根低點（空單為高點）；停損距離必須 ≥ 0.45% × 收盤價（`strategy.py:201, 251`）。
- 目標 1.5R；最長 12 根（60 分鐘）。**沒有任何時段濾網，全天 23 小時都會交易。**

**(2) 經濟邏輯**
「資訊衝擊（放量）之後的短線順勢延續」對原油說得通，常見來源包括 EIA、API、OPEC 新聞與 08:30 的總經數據。這是五支裡經濟故事最好的一支。但回測中 62.6% 的交易發生在 RTH 以外（bundle baseline：夜盤 122 筆 +0.256R，RTH 73 筆 +0.179R）。MCL 夜盤流動性薄，1 tick 滑價的假設偏樂觀。

**(3) 實作正確性**
- 未來函數：未發現。emitting bar 不會被 append 進歷史（`strategy.py:227-229`），與原 HistoryFactor 一致。
- **Session calendar：** bundle 回測只跑 1057 個 `strict_eligible_vendor_safe` session，全部 1283 個中排除了 roll 日、roll 前後日、資料不完整日與假日（`data/official/MCL/…_v3_quality_v1/mcl_calendar_quality_flags.csv`）。live 則每天都交易。被排除的 session：51 筆，**−0.098R**；全 session 合計：246 筆，+0.152R，回測的 +0.218R 因此被高估。
- **Floor：** 回測的 0.45% 乘在 adj 收盤價上，2021 年等於 raw 只要 0.19%；live 是 0.45% raw（adapter）再加 0.5% raw（execution）兩道。原始訊號因此從 300 降到 161。
- **Qty：** bundle baseline 的 qty 中位 11、最大 33，有 24.1% 的交易 > 15 口（practice 上限 15，`config:28`）。
- 成本：回測是 $0.5/邊 + 1 tick。calendar 內：2 tick/邊 → 0.173R；2 tick + $1/邊 → 0.118R；bundle 每邊多 1 tick + $0.5 → 0.227 → 0.155R。**相當敏感**，因為停損以美元計很窄、口數很大。

**(4) 穩健性**

| 情境 | 筆數 | avgR | t | 備註 |
|---|---|---|---|---|
| bundle baseline（calendar） | 195 | 0.227 | — | `qualification/baseline.json` |
| 重現：calendar | 195 | 0.218 | 2.84 | |
| 重現：全 session | 246 | 0.152 | 2.25 | 被排除 session：51 筆 −0.098 |
| live-like（raw floors、cap15、全 session） | 115 | 0.194 | 2.08 | 2022 一年 37 筆 +15.2R / 總 22.3R；**2023 −0.305**；扣掉 2022 約 +0.09R |
| live-like + 2 tick/邊 | 120 | 0.169 | 1.89 | |

- 自家 qualification：
  - `qualification/result.json` 的 outcome 是 **`INSUFFICIENT_EVIDENCE`**，`missing_evidence: attempt_denominator_complete`，`production_promotion_authorized: false`。
  - `selection.json`：`attempt_count: 1`。
  - `deflated_sharpe.csv`：`effective_trial_count 1.0`、`expected_max_null_sharpe 0.0`，也就是**沒有做任何 deflation**。
  - `pbo.json`：insufficient_evidence（CSCV 至少需要 4 支策略）。
  - `search-evidence.json`：`complete:false`，並註明「outcome-exposed」。
- R 網格：0.8/1.0/1.2/1.5/2.0 對應 0.113/0.132/0.133/**0.227**/0.249。plateau 判斷中 target 鄰居 4 個只過 1 個，參數鄰居（量倍數 3.6/4.4）2 個只過 1 個，最後仍被判「passed」（`qualification/plateau.json`）。

**(5) 前測**
- seq 60/62/66：09-01 多 9 口，89.26，max_hold 平倉，+269.82。
- seq 200/202/206：09-14 進場 100.91，6 分鐘後停損，−438.12。
- 拒單：stop_below_floor 1 筆、entry_cutoff 1 筆。另外 8/27 有 2 筆 missing_local_order（漏單）。
- 合計 −168.30 USD。

**(6) 判定：Watch（只做影子觀察，接近 Drop）。**
理由：① 經濟故事最合理；② 但自家結論就是證據不足，而且在 Prompt Lab 約 22,900 個策略中 attempt_count=1、完全沒有 deflation；③ live-like 的 edge 集中在 2022，被排除的 session 為負，對成本敏感，又以夜盤為主。
建議：如果要繼續研究，先只做 RTH 版本，並以 raw floor、全 session 重新驗證。

---

### 2.5 mechanics.lever_arm_release.v1（rank 220，Satellite，15m，2.0R，hold 12）
設定：`config/strategies.v1.json:208-231`；builder：`…/validation-20260904-prompt-f-b1069-r4/bundle/artifacts/builder/builder.py`；邏輯在 `vendor/factor_product/factor_minier/factors/pure_ai_batch_1069_common.py:117-131, 170-195`

**(1) 白話規則（名義上）**
- 時間：bar 起始 09:30–15:30 ET（570–945）。
- 名義條件：前 8 根中，後 4 根有 ≥3 根的「lever」（實體比 × |開盤位置臂|）為正，前 4 根合計 ≤ 0，且分數 > 0.11；當根是「release」K 棒（實體 > 0.016 × 平均寬度、實體比 ≥ 0.45、收在區間上方 ≥ 45%）→ 進場。
- 停損放在當根低點（空單為高點），且需 ≥ 0.45% 收盤價（`pure_ai_batch_103_common.py:15, 63-71`）。
- 冷卻 6 根；2R；最長 12 根（3 小時）。

**(1b) 實際規則（單位 bug）**
`_width(bar) = max(high − low, Fraction(1))`（`pure_ai_batch_1069_common.py:21-22`）。在 MCL 上，09:30–15:45 時段只有 3.8% 的 15m K 棒區間 ≥ $1.00，所以分母幾乎永遠是 1。結果所有「比值」都變成**絕對美元**：
- release 實際上要求實體 ≥ **$0.45**，而且 close − low ≥ $0.45。
- 這類 K 棒的比例逐年差很多：2021 4.5%、2022 18.4%、2023 5.6%、2024 3.2%、2025 2.2%、2026 18.7%。
- 縮放測試（`replicate_lever_arm_out.json`）：價格 ×2 → 369 個訊號，×0.5 → 22 個，原本 134 個。
這個寫法顯然是為大點值的指數期貨（MNQ/ES）設計的，搬到 MCL 後退化成「大波動日的大陽線 / 大陰線突破」。

**(2) 經濟邏輯**
「lever arm」這種物理比喻是 LLM 生成的敘事（pure_ai batch 1069），沒有市場機制可言。實際行為是在挑波動 regime：113 筆中 2022 有 61 筆、2026 有 22 筆，2025 只有 4 筆。附帶一提，additive 調整不會改變美元差，所以這支策略不怕 B-ADJ 平移；它的問題是交易頻率與 edge 隨油價水準和波動率漂移。

**(3) 實作正確性**
- 未來函數：未發現（`CausalWindowFactor.on_bar` 先產生訊號再 append）。
- 時間戳以 bar 起始為準；15:30 的訊號會在 15:45 進場時被 entry_cutoff 擋下。
- 在 $90–104 的價位，live 的 0.5% raw floor 需要 $0.45–0.52，與 release 的 $0.45 要求剛好重疊。價格越高，被拒的單越多。
- calendar：被排除的 session 有 21 筆，**−0.221R**；全 session 合計 134 筆，+0.185R，t 1.9，而且 2022 在全 session 下只剩 +0.025R（71 筆）。

**(4) 穩健性**
- 真正綁住的參數是 `release_fraction`（實為 $0.45）。0.30/0.40/**0.45**/0.50/0.60 對應 +0.103/+0.135/**+0.260**/+0.225/+0.142R。選定值是局部峰值，鄰居只有它的一半左右。
- bundle 的 plateau 只把 `lever_arm_v1_min` 調了 ±10%（0.099/0.121），而這個參數根本沒有綁住（`qualification/plateau_cells.csv`），**所以這個 plateau 測試沒有資訊量**。
- R 網格 0.8–2.0 對應 0.086/0.130/0.177/0.185/**0.262**，選的是最大值。
- 自家 qualification：`INSUFFICIENT_EVIDENCE`、`attempt_count 1`、DSR 用 trial count 1（`qualification/result.json`、`selection.json`、`deflated_sharpe.csv`）。

**(5) 前測**
- seq 91/93/94：09-04 多 7 口，90.89，**5.5 分鐘後**停損 90.22，−476.14。
- seq 90：同時段的 `geophysics.gravity_gradient.v1`（MCL）被 router 判 `higher_priority_signal_selected`。這也說明前測期間的策略集合並沒有凍結（見 §3.4）。

**(6) 判定：Drop。**
理由：① 單位 bug 讓規則與它的敘事脫鉤，實際是在挑波動 regime；② plateau 檢驗失效，選定參數是局部峰值；③ 被排除的 session 為負；④ 自家結論為證據不足。

---

## 3. 前測證據（`runtime/events.jsonl`，2026-08-25 .. 09-16）

### 3.1 MCL 五策略的成交

| seq | 日期 | 策略 | 方向/口數 | 進場 | 出場 | 淨損益 USD |
|---|---|---|---|---|---|---|
| 3/5/8 | 08-25 | ECF7304 | 多/7 | 82.37 | stop 81.69 | −483.14 |
| 60/62/66 | 09-01 | VP | 多/9 | 89.26 | max_hold 89.57 | +269.82 |
| 91/93/94 | 09-04 | LA | 多/7 | 90.89 | stop 90.22（5.5 分） | −476.14 |
| 106/108/113 | 09-07（Labor Day） | ECF7304 | 多/3 | 92.65 | broker_exit 92.58 | −24.06 |
| 139/141/147 | 09-09 | EVL7205 | 多/— | 96.25 | stop（32 分） | −430.10 |
| 180/182/188 | 09-14 | RVM2305 | —/— | 104.28 | stop | −438.04 |
| 190/192/198 | 09-14 | RVM2305 | —/— | 103.76 | stop | −396.04 |
| 200/202/206 | 09-14 | VP | —/— | 100.91 | stop（6 分） | −438.12 |
| **合計** | | | | | | **−2,415.82（≈ −5.1R）** |

- 方向與口數取自 `runtime/audits/practice-*.json`，audit 只到 09-08，之後的資料沒有記錄方向。
- 全組 16 筆合計 −2,768.70，已驗證與 sibling review 一致；MCL 五支佔 87%。

### 3.2 統計意義
用各策略的回測交易 R 分佈，按實際組合（RVM×2、ECF×2、EVL×1、VP×2、LA×1）做 bootstrap（`mcl_v2/forward_boot_out.json`）：
- 期望 +1.65R ± 2.71R。
- 出現 ≤ −5.1R 的機率 ≈ **0.42%**；8 筆中 ≥6 筆滿停損的機率 ≈ 0.41%（回測的滿停損率：RVM 14.7%、ECF 23.4%、EVL 28.1%、VP 33.3%、LA 32.7%）。
- **注意：** 9/14 同一天就有 3 筆虧損，交易彼此相關，獨立假設會高估顯著性；而且這段期間 MCL 在 3 週內從 82 漲到 104，屬高波動的特殊 regime。我的解讀是：前測**本身不足以證明失效**，但與 §2 的事前證據方向一致，是明確的紅旗。

### 3.3 執行面的觀察
- 進場滑價 −3 到 +1 tick；停損出場滑價 0–4 tick（audits），與 1 tick/邊的假設大致相符。
- 漏單與錯誤：8/27 有 3 筆 MCL 的 `missing_local_order`；9/7 遇 ApiError（假日盤收市），之後發生 `operator_approved_rejected_order_recovery`（seq 116）；9/16 `market order failed with error code 9`，服務停止（`runtime/incidents/20260916T150003272224Z-71b8a21575d6.json`）。前測樣本因此是被截斷的。

### 3.4 策略集合不是凍結的
VAB6103（08-26、09-03 曾交易）與 `geophysics.gravity_gradient.v1`（09-04 曾競爭）都不在現行 config 裡；`config/strategies.v1.json` 的 mtime 是 2026-09-08 14:02，EVL 的第一筆交易在 09-09。**前測期間策略組合有更換，這段樣本不能視為同一個凍結組合的 OOS。**

---

## 4. 整體 MCL 組合評估

### 4.1 重疊與方向集中
- 五支都押同一個標的。ECF、EVL 只做多；RVM 有 77% 是多單（147/191）；VP 與 LA 雙向。
- ECF 與 EVL 共用低 effort regime：EVL 有 56% 的 session 同時有 ECF 同向訊號。RVM 與 ECF 同 session 同方向 45 次。
- 9/14 是典型案例：RVM 停損 → 槽位釋放 → RVM 再進場 → 再停損 → VP 進場 → 停損，一天虧 −1,272 USD。single-slot 防得了「同時」持倉，防不了「接連」進場的相關性。

### 4.2 多重檢定 / Deflation
N 個獨立 N(0,1) 的期望最大值與 Bonferroni 95% 門檻：N=50 → 2.25 / 3.09；N=100 → 2.51 / 3.29；N=1,000 → 3.24 / 3.89；N=10,000 → 3.85 / 4.42；N=114,500（≈22,900 × 5 R）→ 4.41 / 4.92。

| 策略 | live 尺度的 t | 搜尋規模（保守估計） | 結論 |
|---|---|---|---|
| RVM2305 | 1.33 | bucket 掃描約 20 萬格，× 變體 × R × floor | 不顯著 |
| ECF7304 | 2.81 | 同上 | 高於 N=100 的期望最大值 2.51，但低於 N=50 的 Bonferroni 門檻 3.09，也低於 N=1,000 的期望最大值 3.24 |
| EVL7205 | 1.71 | 同上 | 不顯著 |
| VP | 2.08 | Prompt Lab 約 22,900 × 5 R | 不顯著 |
| LA | 1.90（全 session） | 同上 | 不顯著 |

試驗之間彼此相關，有效 N 會小於名目 N。但以 Bonferroni 95% 來看，即使只取 N=50（門檻 3.09），也沒有一支能通過。

### 4.3 「bps stop floor 才是真正的篩選器」在 MCL 的驗證
- **legacy 三支：** floor 不是主要篩選器（RVM/ECF 在 0.5% 與 0.75% 下 avgR 接近）。真正的 adj 價格選擇器是 **RVM 的 %-of-price 特徵**。
- **VP：** floor 會大幅改變交易集合（300 → 161 個訊號）。
- **LA：** 「比值」實際上是絕對美元，因此本身就是 regime 選擇器。

### 4.4 Router 的選擇效應
- `SingleSlotRouter`（`src/fm_topstepx_paper/router.py`）按 rank 挑最小的；只要帳戶有部位，其他訊號一律丟棄。前測 3 週內有 27 次 `signals_not_routed: local_slot_occupied`。
- 優先序 RVM(20) > ECF(30) > EVL(130) > VP(160) > LA(220)，前面還有 MNQ 的 VPL025(10) 等。低 rank 策略在 live 實際拿到的，只是「高 rank 剛好空手時」的子樣本；跟單策略回測相比，這是另一個條件分佈。
- 2026-07-09 的 MCL legacy router 研究顯示：1,507 筆輸入只接受 615 筆，r_expect 從 0.231 降到 0.184（`research/results/MCL/router/main_satellite_single_model_router_20260709/router_profiles_summary.csv`）。
- **找不到現行 10 支組合（MNQ+MCL、含 VP/LA）的合併回測。**

### 4.5 Live 最可能怎麼失敗（依可能性排序）
1. **價格尺度錯配**：RVM 在 live 上是另一支策略；VP/LA 的 floor 與 regime 依賴價格水準。
2. **回測 / live 規則不一致**：floor 0.75% adj 對 0.5% raw；手續費 $1/邊對 $1 來回；VP 沒有 15 口上限；VP/LA 排除了 roll 與假日 session，live 照樣交易（9/7 Labor Day 就出了事）。
3. **資料挖掘的回吐**：全樣本 quintile 邊界、R 網格取最大值、沒有 deflation，registration 的 OOS 窗是事後劃分的。
4. **相關的接連虧損**：同一標的、方向偏多、沒有每日次數上限。
5. **資料源差異**：TopstepX 的盤中 bar 與 Databento 的一致性未經驗證（`authorization.json:79` `platform_intraday_parity: "unverified"`）。量比類特徵（RVM、EVL、VP）直接依賴成交量的定義。
6. **營運面**：合約只在啟動時探查（`cli.py:230`），盤中不處理 roll；加上漏單與 API 錯誤，前測樣本被截斷。

### 4.6 建議（僅供決策，本次未更動任何檔案）
1. 五支 MCL 全部改為 `practice_order_eligible=false`。若服務重啟，只保留影子記錄。
2. ECF7304 與 VP：在 raw（或比例調整）尺度、live floor、全 session、live 成本、15 口上限下重新回測，並把真實的搜尋分母納入 deflation。事先寫好停損準則（例如前 40 筆影子交易 avgR < 0，或累計 ≤ −6R 就 Drop）。
3. RVM2305、EVL7205、LA：下架。LA 若要修 `_width` bug，修完就是一支新策略，必須重新做完整驗證，不能沿用舊證據。
4. 制度面：translation gate 不應該能被 price-scale contract 豁免；registration 的 sample_windows 必須在接觸資料之前就固定；qualification 判 `INSUFFICIENT_EVIDENCE` 的策略不得列為 order-eligible；上線前要有整組 10 支的 single-slot 合併回測。
