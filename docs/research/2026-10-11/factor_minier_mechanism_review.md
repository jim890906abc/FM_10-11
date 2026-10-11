# Factor Minier 機制審查報告（唯讀方法論審計）

- 審查日期：2026-10-11（UTC）
- 審查者角色：量化研究方法論審查（只讀程式碼、設定、文件、登錄檔與摘要證據；未執行任何 pipeline、未呼叫 API、未啟停服務、未修改審查目錄以外的檔案，也未讀取大型 bar CSV，只讀了小型的 calendar flags 與 segment offset 檔）
- 唯一寫入位置：`/home/test/Codex/claude_quant_audit/strategy_review_20261011/`

---

## 0. 一頁結論

1. **實際存在兩套互不相通的系統。**「治理版」Factor Minier（`/home/test/Codex/factor_minier`）在統計設計上相當嚴謹，有預先註冊、封存的 campaign、完整的試驗分母、跨試驗 alpha spending `alpha/[j(j+1)]`，以及 synchronized block-bootstrap maxT。可是它在 MNQ 跑了 10 個 campaign、76 次註冊之後，**沒有產生任何 Candidate**（Main／Satellite／Candidate 都是 0）。真正送進 TopstepX Practice 的 10 個策略，來源是**不受治理的 Prompt Lab**（6 個），以及**治理系統自己標成 `legacy_unverified`／quarantined 的舊模型**（4 個）。換句話說，這套治理並沒有管到實際部署的東西。
2. **搜尋廣度極大，但被部署的那條路線完全沒有做多重檢定。** 只計本機 9 個 Prompt Lab 節點，就有 **3,814 個 batch、22,884 個完整策略**，每個策略再回放 5 個 Target-R，合計約 11.4 萬個組態。另一台主機上還有 18 個節點，其中 prompt-f 至少跑到 batch 1204。全域保守估計約 4–6 萬個策略。驗證框架卻把每個 Prompt 候選的 `attempt_count` 設成 1，所以 maxT p 值等於原始 p 值、BH q 值也等於原始 p 值，Deflated Sharpe 的 `effective_trial_count` = 1，PBO 因策略數少於 4 而無法計算。結果是 132 個受驗候選**全部**被判為 `INSUFFICIENT_EVIDENCE`，但仍然有 12 個進入 Practice。
3. **用系統自己的 DSR 公式重算**（只是把試驗數改成合理值）：N=100 時，132 個候選中 0 個達到 DSR≥0.95；N=22,884 時，最佳候選的 DSR 只有 0.24。Bonferroni 在 N=22,884 下需要 p<2.2×10⁻⁶，最佳候選的 p≈2×10⁻⁴。若全部都是虛無假設，22,884 個試驗預期會有約 229 個 p<0.01；實際存活者中 p<0.01 的只有 26 個。**存活者與純雜訊無法區分。**
4. **存在全樣本上的適應性窺探，而且沒有任何未觸碰的 holdout。** Prompt Lab 的 agent 在單一持續 session 裡（例如 prompt-a 一個 session 就有 942 個回合）讀取先前每個策略的全期 PF、MDD 與最佳 Target-R，然後自行迭代 v1→v5。提示詞明文要求「不得因可能過擬合、經濟故事不足而自行淘汰」。
5. **LLM 構想幾乎沒有帶來先驗資訊。** 存活者的程式骨架高度一致：N 根 K 棒視窗，加上一個 OHLC 幾何分數（signed body、close location、wick、range step 的任意代數組合），加上門檻，再加上 envelope breakout，停損放在訊號棒極值，最後是固定 R 目標或 15:45 強制平倉。名稱則是隱喻詞彙（plasticity、paradox、optometry、spectrometry、geophysics、epigenetics、mechanics、hydraulics……），22,884 個嘗試共用了 2,185 個不同的命名前綴。不同名稱底下還出現逐筆相同的交易集。
6. **Forward 已經和回測相矛盾，而且服務已停擺。** 2026-08-25 到 09-16 大約 17 個交易日，共 16 筆平倉交易：5 勝 11 敗，淨損 −2,768.70 USD，平均 −0.35R。回測分布（router v3，1,427 筆）的平均是 +0.20R／+87 USD，用 bootstrap 估計「16 筆平均 ≤ −173 USD」的機率約 **0.6%**。9/8 改成 10 個策略後的 7 筆**全數虧損**（−2,456 USD；在回測勝率下發生的機率約 0.3%）。`factor-minier-practice.service` 自 2026-09-16 起處於 failed 狀態，150 個 clean session 的門檻連 1/8 都還沒走到。
7. **判定：以目前的實作方式，方法有根本缺陷。**「LLM 發明因子＋機器閘門」這個概念本身並非不可行，但必須重構成小型且有先驗的假設空間、全域計數、物理隔離的 holdout、基準比較，以及組合層級的檢定，才可能做到「修正後可行」。

---

## 1. 審查範圍與方法

讀取的主要來源（只挑代表性目錄，近似重複的副本沒有逐一讀）：

| 主題 | 路徑 |
|---|---|
| 治理版契約／政策 | `factor_minier/AGENTS.md`、`factor_minier/README.md`、`factor_minier/config/research_policy.json`、`factor_minier/tools/validation/gate_thresholds.json`、`factor_minier/docs/UNIVERSAL_ATOMIC_RESEARCH_OBJECTIVE.md`、`factor_minier/docs/PROMPT_ONLY_VS_GOVERNED_FACTOR_MINIER.md` |
| 治理版實際產出 | `factor_minier/research/MNQ/EXPERIMENT_LEDGER.jsonl`、`factor_minier/research/MNQ/CURRENT_STATE.md`、`factor_minier/research/shared/STRATEGY_CANDIDATE_REGISTRY.md` |
| Prompt Lab | `factor_minier_prompt_lab/README.md`、`factor_minier_prompt_lab/config/{a,b}.json`、`factor_minier_prompt_a_product/PROMPT_LAB_OBJECTIVE.md`、`factor_minier_prompt_*_runtime/research_memory/*.memory.v1.json`、`factor_minier_prompt_lab_state/prompt-a.json` |
| 策略驗證 | `factor_minier_strategy_validation/{README.md,policy/qualification.v1.json,src/fm_strategy_validation/*.py,runs/*}` |
| Router | `factor_minier_router_validation/runs/router-replay-v3-current-practice-16/{summary.json,accepted_trades.csv}` |
| Forward | `factor_minier_topstepx_paper/{README.md,config/strategies.v1.json,runtime/events.jsonl,runtime/audits/*,runtime/incidents/*,evidence/*}`、git 歷史 `fcc9520`→`b79f2dc` |
| 資料 | `factor_minier/data/official/{MNQ,MCL,MGC}/*/segment_offsets.csv`、`*_calendar_quality_flags.csv`、`factor_minier/research/results/MCL/15m/legacy_revalidation_v1_shared_core_diagnostic/summary.json` |

自行重算的部分都只用小型摘要檔，包括：research memory JSON、validation 的 `qualification/*.json`／`deflated_sharpe.csv`、router 的 `accepted_trades.csv`（380 KB）、`events.jsonl`（96 KB）。

**限制：** 另一台主機上 18 個 Prompt 節點（d–i、p–aa；見 `factor_minier_prompt_lab/config/b.json`）的 runtime 不在本機，所以全域試驗數只能用下限加上推估。

---

## 2. Q1：實際存在的端到端管線

### 2.1 三條（加一條）路線

| 路線 | 構想生成 | 編譯／執行 | 評估資料 | 閘門 | 實際產出 |
|---|---|---|---|---|---|
| A. 舊版 Prompt-only（2026-07 以前） | 人＋agent 在聊天室裡寫 scanner | 每個 scanner 各自的私有執行邏輯（**同一根 close 進場**、會擴張窄停損） | 全期 | 人工依 PF／勝率判斷 | VPL025、RVM2305、ECF7304、EVL7205、VAB6103、M5PSC003 等「Main」宣稱（`research/shared/STRATEGY_CANDIDATE_REGISTRY.md`，全部標為 `legacy_unverified`） |
| B. 治理版 v1／Factor DSL（`factor_minier`） | `proposal_author`（最強模型）一次產生至少 3 倍 slot 數的 typed proposal；Python 依 taxonomy 與多樣性固定 5–20 個 slot | 一次只餵一根 bar 的 bubblewrap／systemd 沙箱 builder，配合共用執行引擎；每個 slot 固定「2 variants × 2 targets」 | discovery／validation／confirmation 三段窗口（但歷史資料被明文標為 `legacy_contaminated`） | Candidate 要求 PF≥1.3、meanR≥0.15、MDD≤25%、每年≥13 筆，**加上** synchronized block-bootstrap maxT、跨試驗 `alpha/[j(j+1)]`、至少 2 萬次抽樣、plateau；Main／Satellite 只接受 `true_oos`（150 個 forward session 加外部 broker/WORM） | MNQ ledger 有 301 筆記錄：10 次 campaign open／close、78 次 slot claim、76 次 register、49 次 discovery_complete、76 次 archived，**0 次 candidate_locked**（`research/MNQ/EXPERIMENT_LEDGER.jsonl`）；`CURRENT_STATE.md` 寫明 Main/Satellite/Candidate = 0 |
| C. Prompt Lab／Pure-AI（V2 `factor_minier_v2_atomic_minimal` 衍生） | 27 個持續記憶的 Codex session（`gpt-5.6-luna`、xhigh），每回合一個 batch 寫 6 個策略；同一家族最多 v5 | V2 共用引擎，逐根 bar 執行；每個策略回放 5 個 Target-R（0.8／1.0／1.2／1.5／2.0） | **全期**（MNQ 2019-04 至 2026-06；MCL 2021-07 至 2026-06） | 僅數值分類：Trace（PF≥1.2…）、Candidate（PF≥1.3、meanR≥0.15、MDD≤25%、每年≥13）；文件明說「正式 OOS、Bootstrap、參數高原留到後續框架」 | 本機共 22,884 個策略，其中 107 個 candidate、833 個 trace |
| D. Luna／Sol 節點（V2 fixed-six） | 類似 C，但走 outcome-blind 的 concept authorship | 同上 | 同上 | 同上 | `factor_minier_luna_*_runtime` 約 4.7k 筆嘗試記錄（可能含重複），未見到進入 Practice 的 |

### 2.2 後段：從候選到 Forward

1. **策略驗證**（`factor_minier_strategy_validation`）：把 Prompt Lab 的 candidate 凍結成 bundle，在**同一段歷史資料**上計算 baseline 門檻、年度穩定性（至少 3 個活躍年、獲利年 ≥50%、單一年佔正貢獻 ≤60%、剔除最佳年後仍為正）、4 段時間 fold（標示 `historical_temporal_diagnostic_not_true_oos`）、5 根 session 的 block bootstrap（下 5% 分位的 mean R > 0）、selection maxT／BH（≤0.05）、plateau（一個參數 ±10%、Target-R 相鄰值），以及 PBO／DSR（僅作診斷）。結果分為 `PAPER_SIM_ELIGIBLE / NOT_ELIGIBLE / INSUFFICIENT_EVIDENCE / BLOCKED`。
2. **Router**（`factor_minier_router_validation`）：單一 slot、每筆風險 500 USD 的組合重播。非 base 策略使用凍結的單獨交易流，這一點治理文件本身禁止（`UNIVERSAL_ATOMIC_RESEARCH_OBJECTIVE.md` §Portfolio Construction 要求「Do not route completed standalone trades」）。
3. **Practice**（`factor_minier_topstepx_paper`）：TopstepX Practice 帳戶，以 REST bar 觸發訊號，router 為 `single_slot_500`（最多同時 1 個部位、總初始風險上限 500 USD、Practice 最多 15 口）。2026-08-25 上線時是 16 個策略，2026-09-08 由使用者選定保留 10 個（commit `b79f2dc`）。

### 2.3 關鍵門檻與執行參數

| 參數 | 治理版 policy | Prompt Lab／V2 config | Practice adapter |
|---|---|---|---|
| 進場 | next_bar_open | next_bar_open | 下一根 bar 收盤後送 market order |
| 碰撞 | stop_first | stop_first（進場棒可成交） | broker OCO bracket |
| 強制平倉 | 15:45 ET | 15:45 ET | 15:45 ET |
| MNQ 停損下限 | 33 bps（以 B-ADJ 價計） | 0.33% | 0.33% |
| **MCL 停損下限** | **75 bps** | **0.50%** | **0.50%** |
| 滑價 | CLI 指定 | MNQ／MYM 每邊 2 tick；MCL／MGC 每邊 1 tick | 同 V2 |
| 佣金 | 預設來回 2.0 USD | 每邊 0.5 USD（含滑價後約為 prompt 所說「來回 3 USD」） | — |
| 風險／本金 | 500／10,000 | 500／10,000 | 500 上限、15 口上限 |
| Holdout | 歷史資料 = `legacy_contaminated`；Main 需要剛好 150 個 clean forward session | 無 | 實際沒有執行 150-session 閘門（直接下 Practice 單） |

來源：`factor_minier/config/research_policy.json`、`factor_minier_prompt_a_product/config/*.json`、`factor_minier_topstepx_paper/src/fm_topstepx_paper/execution.py:38-41`。

---

## 3. Q2：搜尋廣度、多重檢定與 holdout

### 3.1 試驗數量（本機可驗證的下限）

依 `factor_minier_prompt_{a,b,c,j,k,l,m,n,o}_runtime/research_memory/*.memory.v1.json` 逐一統計：

| 節點 | 標的／週期 | batch 數 | 策略數 | trace | candidate | 不同 lineage |
|---|---|---:|---:|---:|---:|---:|
| prompt-a | MNQ 5m | 899 | 5,394 | 142 | 30 | 3,652 |
| prompt-b | MNQ 15m | 1,209 | 7,254 | 511 | 70 | 4,501 |
| prompt-c | MGC 5m | 899 | 5,394 | 104 | 5 | 3,893 |
| prompt-j | MGC 5m | 136 | 816 | 29 | 0 | 291 |
| prompt-k | MGC 15m | 140 | 840 | 16 | 1 | 511 |
| prompt-l | MYM 5m | 131 | 786 | 3 | 0 | 432 |
| prompt-m | MYM 15m | 153 | 918 | 20 | 1 | 729 |
| prompt-n | MGC 5m | 125 | 750 | 2 | 0 | 461 |
| prompt-o | MYM 5m | 122 | 732 | 6 | 0 | 576 |
| **合計** | | **3,814** | **22,884** | **833** | **107** | |

- 依標的／週期彙總：MNQ 5m 5,394；MNQ 15m 7,254；MGC 5m 6,960；MGC 15m 840；MYM 5m 1,518；MYM 15m 918。MCL 只在遠端節點跑（prompt-e 是 MCL 5m，prompt-f 是 MCL 15m）。
- 每個策略都回放 5 個 Target-R，再挑「PF 最佳」的那一個（`best_observed_target_by_profit_factor`），所以本機有效組態約 **114,420 個**。
- 遠端 18 個節點：驗證目錄中可以看到 prompt-f 至少到 b1204、prompt-a 到 b762（本機確認為 899 個 batch）、prompt-h 到 b603、prompt-d 到 b606、prompt-e 到 b342（`factor_minier_strategy_validation/plans/*`、`runs/new-candidates-20260904-v1/*b1204*`）。如果遠端平均有 300–700 個 batch，**全域約 4–6 萬個策略、20–30 萬個 Target 組態**。
- 這還沒有計入舊版 Prompt-only 時期的試驗。命名序號如 ECF7304、RVM2305、VAB6103 暗示有數千次嘗試，但治理版的 legacy inventory 只登錄了 MNQ 5m 16 個、MNQ 15m 3 個、MCL 15m 6 個、MCL 5m 3 個家族（`factor_minier/config/legacy_attempt_inventories/*.json`）。另外還有 Luna／Sol 約 4.7k 筆，以及「選哪個標的」這一層的隱性試驗：8 個 scope 中只有 MNQ／MCL 有策略進入 Practice。
- 運算節奏：prompt-a 平均約 10 分鐘一個 batch（`research_memory` 時戳 20:03、20:18、20:29…），單一 session 942 回合，最後以 `"prompt-a exhausted three-digit batch namespace"` 停止（`factor_minier_prompt_lab_state/prompt-a.json`）。

### 3.2 存活漏斗

```
≥22,884 個策略（本機）+ 遠端 ≈ 4–6 萬
  → 107 個 numeric candidate（本機，0.47%）／833 個 trace
  → 132 個進入驗證（含遠端；5 個驗證回合）
       失敗項目：plateau 48、maxT/BH 19、年度 14、bootstrap 1
  → 75 個「無任何 failed check」（但 100% 是 INSUFFICIENT_EVIDENCE）
  → 16 個進入 Practice（12 個 Prompt + 4 個 legacy；另有 VAB6103／ODO003／M5PSC003 等）
  → 2026-09-08 保留 10 個
```

132 個候選裡還有重複：`prompt-mcl-15m-high-low-spread-centering` 與 `prelive-r2-prompt-f-b370-r1` 的交易集逐筆相同；`prompt-mnq-5m-return-sign-transition` 與 `prelive-r2-prompt-a-b375-r2` 也相同；`range_spacing_recurrence.v3` 與 `range_body_conversion.v5` 的 net-R 序列完全相同。另外還有大量同一家族 v2–v5 並存，例如 volume_price_divergence v2/v3/v4（PF 都是 1.50、交易數 139–141）、counterfactual v2×2/v3/v4、breadth v1–v3、ordinal v2–v4、week_open_swing_spacing v3–v5。

### 3.3 部署路線上的多重檢定：形式上有，實質上是 N=1

`factor_minier_strategy_validation/src/fm_strategy_validation/prompt_candidates.py:391-433` 為每個 Prompt 候選建立的 `attempt-matrix.csv` **只有候選自己一欄**，`search-evidence.json` 則寫成 `{"complete": false, "attempt_ids": [candidate_id]}`。後果如下：

- `selection_adjustment()`（`statistics.py`）在 1 欄矩陣上計算的 single-step maxT p 值 = 原始 p 值，BH q 值 = 原始 p 值（例：`validation-20260904-prompt-f-b1069-r4/qualification/selection.json`：`attempt_count: 1`，三者都是 0.00775）。
- DSR 使用 `effective_trial_count=float(len(attempt_ids))=1`，所以 `expected_max_null_sharpe = 0`（`run.py:207`；`deflated_sharpe.csv` 顯示 DSR probability 0.996）。
- `cscv_pbo` 要求至少 4 個策略，因此每個候選都只能得到 `"insufficient_evidence"`。
- `qualification.py` 遇到 `attempt_denominator_complete != True` 就判 `INSUFFICIENT_EVIDENCE`。**132／132 個候選都是這個結果**，卻仍然被挑進 Practice，挑選依據是 `validation-summary.json` 中自訂的「five core」與 `priority_practice_candidate` 處置。

**依系統自己的公式重算 DSR**（只是把試驗數改成合理值；資料取自 132 個 `deflated_sharpe.csv` 的 session Sharpe、偏態、峰度、樣本數）：

| 假設試驗數 N | E[max z] | DSR≥0.95 的候選數 | 最大 DSR |
|---:|---:|---:|---:|
| 1（系統現況） | 0 | 118／132 | 1.000 |
| 100 | 2.53 | **0／132** | 0.823 |
| 1,000 | 3.26 | 0／132 | 0.558 |
| 22,884（本機下限） | 4.06 | 0／132 | 0.236 |
| 50,000（全域估計） | 4.24 | 0／132 | 0.181 |

其他對照：
- Bonferroni（N=22,884，α=0.05）需要 p<2.2×10⁻⁶；最佳存活者 `range_location_cell_transition.v3` 的 p=0.0002，差了約 100 倍。
- BH-FDR：即使只取本機 N，第一名也需要 p≤2.2×10⁻⁶，沒有任何候選通過。
- 若全部是虛無假設，22,884 個獨立試驗預期有約 229 個 p<0.01；實際存活且 p<0.01 的只有 26 個。最小 p 的期望值約 1/22,885≈4.4×10⁻⁵，比任何存活者都小。
- 這些 p 值本身也不是有效的單次檢定，因為候選正是在同一段樣本上被挑出來的（selection on the same sample）。

**結論：** 部署路線**沒有**控制假發現。PBO、DSR、maxT、BH 都已寫成程式，但輸入的分母是 1，所以全部失效。真正會擋人的只剩 plateau、年度穩定性與 bootstrap 這三項，而它們全部是樣本內檢查，對全樣本適應性搜尋幾乎沒有防禦力。

### 3.4 治理版的統計設計：正確但無檢定力

治理版的 `alpha/[j(j+1)]` 序貫 alpha spending（`tools/research_core/cross_trial_dominance.py:22`、`research_policy.json: holdout_policy.cross_trial_alpha_spending_rule`）可以保證 FWER≤α，因為 Σ1/(j(j+1))=1，數學上沒有問題。但它的代價是：第 j=76 次嘗試只能分到 α≈0.05/5,852≈8.5×10⁻⁶。

以實際的效果量來看：每筆 R 的 SD≈0.97（router 回測），每個策略約 100–200 筆，mean R≈0.2，對應 t≈2–3。在 10⁻⁵ 等級的 α 下，檢定力接近 0。所以 76 次註冊、0 次 Candidate 這個結果完全符合預期，原因不只是「市場沒有 edge」，也包括「規則設計成必然不會通過」，再加上多個 framework blocker（`CURRENT_STATE.md` 記錄 slot-001／002 因 `2026-07-01` 沒有 segment offset 而 blocked）。這逼使操作者繞到 Prompt Lab，形成「嚴格但沒產出」和「有產出但不嚴格」的雙軌。

### 3.5 Holdout 重用與適應性窺探

- Prompt Lab 的 atomic screen 每次都在**完整歷史**上計算（`mnq-5m-574.atomic-screen/atomic-screen.v1.json` 中 annual 涵蓋 2019–2026）。
- Agent 的記憶檔逐項列出每個舊策略的 PF、meanR、MDD、交易數、最佳 Target-R（`research_memory/mnq_5m_atomic_batch_574.memory.v1.json`），提示詞也要求「先回顧本聊天室已測過的構想**與績效**，自由選擇最值得嘗試的 6 個」（`PROMPT_LAB_OBJECTIVE.md`）。
- 候選假說直接引用先前結果進行調整，例如 `close_location_divergence.v4`：「A shorter, stronger body/location disagreement may improve the weak B283 release screen」（`plans/prelive-round-20260830-v1/inventory.json`）。
- 驗證階段的 temporal fold、年度與 bootstrap 都用同一段資料。2026-07-01 到 08-24 大約 40 個 session 的新資料本來可以當作小型 holdout，**但沒有看到被使用**。
- 閘門也被事後修改：0904 回合的 five-core 定義把 Target-R plateau 改為「reference only; not a rejecting condition」，參數 plateau 改為「兩個 ±10% 鄰居都要過」，這和 `policy/qualification.v1.json` 的規則不同（`runs/new-candidates-20260904-v1/validation-summary.json`）。翻譯不變性也從 legacy 時期的 admission blocker（`legacy_revalidation_v1_shared_core_diagnostic/summary.json: admission_blocker`）變成 policy 1.13 的 `arbitrary_translation_invariance_required: false`。

### 3.6 「`legacy_contaminated` 標籤＋150 個 forward session」是否足以修補？

- **原則上方向正確。** 歷史資料已經被用過，只有新資料才能驗證，這個認知本身是成熟的。
- **但實務上不足：**
  1. **沒有被執行。** 送進 Practice 的 16／10 個策略沒有任何一個經過 150-session 閘門，而且是直接下單（Practice 雖然不是真錢，卻被拿來當作 forward 驗證）。
  2. **單一策略檢定力不足。** 每個策略每年約 15–25 筆，150 個 session 約等於 0.6 年，也就是約 12 筆，mean R 的 SE≈0.28R，無法區分 +0.2R 和 0。若要以 80% 檢定力、單尾 α=0.05 偵測 mean R=0.2（SD 0.97），需要約 145 筆，**單一策略要 6–8 年**。
  3. **組合層級才有檢定力。** router 回測每年約 287 筆，150 個 session 約 170 筆，SE≈0.074R，可以偵測 0.2R。但前提是事先固定組合成員，不能中途換人；9/8 的 16→10 重選已經違反這一點。
  4. 如果 forward 結果再被拿來從 10–16 個策略中挑選，forward 本身就變成新的一層選擇，需要再做一次校正。
  5. 服務自 9/16 起停擺，forward 時鐘停在約 17 個 session。

---

## 4. Q3：LLM 構想是先驗資訊，還是加了敘事的隨機搜尋？

### 4.1 程式碼樣本（4 個 Practice 策略）

| 策略 | 實際邏輯（去掉敘事之後） | 參數數 |
|---|---|---:|
| `plasticity.close_plasticity_break.v2`（MNQ 15m） | 12 根視窗：前 8 根計算創新高 close 的次數（門檻 0.06×range、至少 4 次），後 4 根要求 ≥60% 陽線且 ≥3 根實體 ≥0.18；收盤突破 12 根高點＋0.3% envelope buffer、實體 ≥0.075 → 做多（空方對稱）。停損放在訊號棒低點。 | 6 |
| `paradox.ohlc_contradiction_resolution.v3`（MNQ 15m） | 對最近 10 根計算 `body*endpoint + endpoint/3 + (body-endpoint)/4`（任意代數組合）做 recency 加權平均；10 根中至少 8 根同號，最後一根 close location ≥0.78；接著做 16 根 envelope breakout＋冷卻期。 | 5 |
| `week_open_swing_spacing.v5`（MNQ 5m） | 只計週一到週三的 bar；高低點同向 step 用 phase·|phase|·persistence 加權，比較後半段與前半段的差，再接 envelope breakout。7,339 個事件中最後只有 163 筆成交。 | 4 |
| `mechanics.lever_arm_release.v1`（MCL 15m） | 8 根視窗：`ratio × |open_arm|`，要求前 4 根和為負、後 4 根至少 3 根為正且最後一根 ≥ 第 5 根，再加 release trigger 與冷卻，時段 9:30–15:45。同一個 batch 1069 的另外 5 個因子名稱分別是 Hydraulics、Cartography、Chemistry、Reliability、Triangulation，用的都是同一組 body／wick／open-arm 特徵的小幅代數變形。 | 7 |

來源：`factor_minier_strategy_validation/runs/*/bundle/artifacts/builder/builder.py`、`factor_minier_topstepx_paper/vendor/factor_product/factor_minier/factors/pure_ai_batch_{580,1069}_*.py`。

### 4.2 判斷

- **共同骨架是「動能確認＋N 根突破」。** 停損在訊號棒極值，出場是固定 R 或強制平倉。LLM 產生的只是突破前面的過濾器。在舊版 MCL 重驗中，68–79% 的交易是 15:45 強制平倉出場（RVM2305：191 筆中 151 筆 force_flat，target 只有 12 筆；`legacy_revalidation_v1_shared_core_diagnostic/summary.json`），可見 Target-R 幾乎沒有作用，在 5 個 Target 中挑 PF 最高者等於在擬合雜訊。
- **敘事是事後貼上的。** 前綴詞彙極度發散：22,884 個嘗試有 2,185 個不同前綴，包括 statistics、microstructure、auction、geometry……以及 optometry、spectrometry、geophysics、epigenetics、annealing、constellation 等科學隱喻。提示詞明文指示：「不得因為複雜、可能過擬合、經濟故事不足……而自行淘汰」，目標是「盡量找到候選」（`PROMPT_LAB_OBJECTIVE.md`）。
- **資訊集被限制在單一商品的 OHLCV。** 沒有訂單簿、跨市場、期限結構、總經事件日曆或資金流。「microstructure／orderflow」這類名稱實際只能用 bar 的 OHLC 與 volume 去近似。
- **不同名稱，相同交易**（見 §3.2），可見「新穎性」是語意層面的，不是行為層面的。
- **可能真實存在的 edge** 是股指期貨日內動能／突破延續，這在文獻中早有記載（例如首半小時報酬預測尾盤）。MNQ 15m 的 candidate 率（約 1%）明顯高於 MGC 5m（約 0.1%），和這個解釋一致。如果真是如此，3 行的 Donchian／ORB 規則就能捕捉到，**LLM 的增量必須用「同執行規則下的簡單突破基準」來檢驗，但目前完全沒有做這種基準比較。**
- **公平地說，LLM 確實有價值：** 它能大量產生語法正確、因果安全（只用已完成 K 棒）、可帶狀態的程式碼，成本也低。但在貝氏意義上，它沒有提供**先驗資訊**。它的功能比較接近「受限語法下的冗長隨機生成器＋看著 PF 爬山」。

---

## 5. Q4：回測真實性

### 5.1 做得好的部分（應予肯定）

- next-bar-open 進場、`stop_first` 碰撞、tick 往不利方向取整、每邊滑價、佣金計入、15:45 ET 強制平倉、不留倉過夜（`research_policy.json: canonical_execution`、V2 `execution.py`）。
- 治理版的 builder 一次只收到一根 bar，跑在 bubblewrap／systemd 沙箱裡，沒有網路、讀不到 workspace，在結構上杜絕未來資料洩漏（`AGENTS.md` §Research Integrity）。
- 不合成缺漏 bar；holiday、degraded、cadence 不完整的 session 保留在指標流中，但不准成交或計分。
- 成本相對 R 很小：停損寬（MNQ 中位數 74–136 點，MCL 0.47–0.98 USD），2 tick 滑價約佔 1R 的 1–3%，**成本模型不是主要風險**（MCL 早期大口數的交易例外，見下文）。

### 5.2 問題

1. **有效樣本遠短於名目區間。** MNQ 的 `strict_eligible_vendor_safe` session 數：2019 年 0/171、2020 年 0/259、2021 年 121/259，2022–2026 每年約 230（`data/official/MNQ/..._ny1800_v1/mnq_calendar_quality_flags.csv`）。所以 MNQ「2019–2026」實際上是 **2021H2–2026H1，約 1,180 個 session**；MCL 從 2021-07 開始，約 1,066 個 session。每個策略只有 80–200 筆交易。trades/year 用 7.15 年當分母，會低估活躍年的實際頻率。已知的 Databento 缺口 2020-02-28、2020-06-30 被標為 `vendor_degraded`，又落在 MNQ 的不合格期間，對 MNQ 計分沒有影響。
2. **Additive B-ADJ 扭曲百分比門檻與價格比率特徵。** 偏移量：MNQ 2019 年 +3,404.5 點（約 1.44 倍）、MCL 2021 年 −42.84（約 0.43 倍）、MGC 2016 年 +770.5（約 1.58 倍）（`segment_offsets.csv`）。具體影響：
   - router 回測中，MCL 2021 年的進場價中位數是 **31.14**（原始價格約 70），因此 0.5% 的停損下限在原始價格上只約等於 0.22%，**比現在寬鬆約 2.3 倍**。
   - 同年部位**最多 33 口**（中位數 10 口），但 Practice 上限是 15 口。早期的交易母體與部位規模在 live 中無法重現。
   - 舊版 MCL 公式直接使用 ATR/close、range/close、close/lagged_close，曾被判為 admission blocker（`legacy_revalidation_v1_shared_core_diagnostic/summary.json`），之後政策改成「不要求翻譯不變性」，相關模型照樣進入 Practice。
3. **各階段的停損下限不一致。** MCL 在治理版 policy 和舊版重驗中是 75 bps，在 Prompt Lab 和 Practice 是 50 bps（`execution.py:41`）。4 個 legacy MCL 策略在 Practice 中跑的停損下限，和它們被重驗時的設定不同。
4. **Reject 型停損下限其實是一個強力的波動率過濾器。** week_open 有 98% 的事件因停損不足下限被拒；Forward 中 week_open 被拒 61 次、range_shape_entropy 被拒 24 次（`events.jsonl`）。這個過濾器的鬆緊度又隨 B-ADJ 偏移在時間上漂移（見第 2 點）。
5. **舊版宣稱的績效是用不可達成的成交算出來的。** legacy 是「same-close entry」，而且會擴張窄停損。重驗後 RVM2305 的 PF 從宣稱的 2.09 變成 2.06，ECF7304 從 1.64 變成 1.50，VAB6103 從 1.75 變成 1.62。VPL025 的 R-expect 0.189，低於 Main 門檻，而且已被 quarantine（`docs/PRACTICE_SHADOW_LOCK.md`）。M5PSC003 在 2026-07-10 被記為「不可重現」（`research/MNQ/CURRENT_STATE.md`），但 2026-08-28 仍在 Practice 交易。
6. **Router 組合重播不是因果重播。** 非 base 策略使用凍結的單獨交易流（`summary.json: limitations`），而 2,627 個候選事件中有 1,200 個（約 46%）被單一 slot 擋掉、只接受 1,427 個，所以組合結果對優先序非常敏感。
7. **合約選擇的存活偏誤。** 單一期貨用 TradingView 的換月表連續化，沒有傳統的存活偏誤。但「標的／週期 scope 的選擇」本身是隱性試驗：MGC 有 7,800 個策略、MYM 有 2,436 個，都沒有策略進入 Practice；最後只部署 MNQ／MCL，這一層選擇沒有被計入分母。
8. **Live 與回測的運作差異。** 08-27 的 audit 判 `failed`，有 3 筆預期訂單在本地缺失（`missing_local_order`）；09-07 出現 `missing_broker_fill`；兩次 `order_submission_uncertain` 造成停機；shadow 觀測到 MCL 的 volume 與 REST bar 不一致（`evidence/practice-resilience-20260908.md`）。Practice 的成交是模擬撮合，不能當成真實成交品質的證據。

---

## 6. Q5：工程與研究的平衡

### 6.1 複雜度量化

- `factor_minier/tools`：472 個 Python 檔、約 **33.6 萬行**，其中 `researchctl.py` 12,680 行、`research_core` 22.2 萬行；`tests` 有 177 個檔、11.2 萬行；`config` 有 229 個檔，其中 **188 個 JSON schema**，命名如 `innovation_fidelity_legacy_preservation_*`、`agent_builder_forward_continuation_*`、`factor_dsl_taxonomy_review_admission_*`。
- `/home/test/Codex` 下有 **165 個** factor-minier 相關的頂層目錄，合計 **8.6 GB**：包括 26 組 product／runtime、24 個 `*-index-*`、8 份 shared_authority release、v2_gen2／gen3／d6_impl／functional／free_discovery_dev、fmv2 workflow 003–015、`fm-pure-ai-prepare-copy*`（每份 380 MB）等等。
- systemd 中有 **118 個 failed 狀態的 transient unit**（大多是 `factor-miner-worker-*` 與 `factor-minier-context-*`），`factor-minier-practice.service` 本身也是 failed。
- `AGENTS.md` 有 31 KB，大量篇幅在處理 agent 交易復原、prepared release 處置、跨 session 監督、發佈節奏等等，屬於**防止 coding agent 漂移或作弊**的機制，而不是處理市場統計的問題。

### 6.2 治理處理的是哪一類風險？

| 風險 | 治理是否處理 | 評語 |
|---|---|---|
| 程序／完整性（竄改、重跑、刪除失敗、chat 記憶漂移） | ✅ 非常充分 | hash chain、write-once、slot 一旦 claim 即消耗、fail-closed |
| 未來資料洩漏 | ✅ 充分 | 一次一根 bar 的沙箱 builder |
| 執行一致性 | ✅ 大致做到 | 共用引擎；但各階段停損下限不一致 |
| 多重檢定 | ⚠️ 只在治理路線有，而且過嚴；部署路線上是 N=1 | 兩條路線之間沒有共用的試驗計數器 |
| 適應性窺探／holdout | ❌ | 承認歷史資料已污染，卻沒有建立任何物理隔離的 holdout；Prompt Lab 讓 agent 直接看到全期績效 |
| 經濟先驗／基準 | ❌ | 完全沒有和簡單基準（突破、ORB、隨機進場＋相同出場）比較 |
| 資料尺度（B-ADJ 比率） | ⚠️ | 有記錄，但最後選擇「允許」 |
| Forward 檢定設計（檢定力、停止規則、組合層級） | ❌ | 150 session 是固定期限，不是檢定力計算的結果；Practice 也沒有執行 |

**結論：** 這套嚴謹度主要處理的是**程序與完整性風險**，以及「不信任 coding agent」的問題。它最強的統計設計（alpha spending、maxT）放在一條沒有產出的路線上；真正決定部署的路線則幾乎不受它約束。規則也在回合之間改動（plateau 定義、翻譯不變性），重複的 runtime 與被放棄的版本大量堆積，這些都是明確的**複雜度成本**證據：工程時間大多花在 meta 基礎設施，而不是驗證 alpha。

---

## 7. Q6：Forward 實績與回測預期的比較

### 7.1 實績（`factor_minier_topstepx_paper/runtime/events.jsonl`，共 226 個事件，hash chain 連續）

| 日期 | 策略 | 出場原因 | 淨損益 USD |
|---|---|---|---:|
| 08-25 | ECF7304 | stop | −483.14 |
| 08-26 | VAB6103 | force_flat | +140.94 |
| 08-28 | M5PSC003 | stop | −349.22 |
| 09-01 | week_open_swing_spacing.v5 | max_hold | +470.56 |
| 09-01 | mcl.volume_pulse_followthrough.v2 | max_hold | +269.82 |
| 09-02 | VPL025 | force_flat | +33.78 |
| 09-03 | VAB6103 | force_flat | +104.94 |
| 09-04 | mechanics.lever_arm_release.v1 | stop | −476.14 |
| 09-07 | ECF7304 | broker_exit | −24.06 |
| 09-09 | volume_price_divergence.v1 | stop | −411.44 |
| 09-09 | EVL7205 | stop | −430.10 |
| 09-10 | VPL025 | force_flat | −213.22 |
| 09-11 | VPL025 | force_flat | −129.22 |
| 09-14 | RVM2305 | stop | −438.04 |
| 09-14 | RVM2305 | stop | −396.04 |
| 09-14 | mcl.volume_pulse_followthrough.v2 | stop | −438.12 |

- 合計 16 筆，**5 勝 11 敗（31%）**，淨損 **−2,768.70 USD**，平均 −173 USD（約 −0.35R）。
- 9/8 改成 10 個策略之後：**7 筆全部虧損，共 −2,456 USD**。
- 訊號被拒共 90 次，其中 89 次是 `stop_below_floor`；因 slot 被佔而沒有路由的有 27 次。
- 2026-09-16 15:00 UTC 出現 `order_submission_uncertain`（"market order failed with error code 9"），之後服務進入 failed，至今（10/11）沒有恢復。

### 7.2 與回測比較

- router v3（16 個策略、單一 slot、2021-07 至 2026-06）：1,427 筆，mean R +0.202，SD 0.968，每筆平均 +87.1 USD（SD 428），勝率 56.6%，PF 1.61，MDD 3,380 USD（是 reference buffer 的 169%）。年度 mean R 落在 0.18–0.25，**異常平滑**。年度穩定性過濾器本來就會偏好這種曲線，這是選擇偏誤的典型特徵。
- 從回測交易做 bootstrap，16 筆平均 ≤ −173 USD 的機率 ≈ **0.59%**；在回測的虧損機率（43.4%）下，連續 7 筆虧損的機率 ≈ 0.43⁷ ≈ **0.3%**。
- **解讀時的保留：** 樣本很小；中途更換過策略組合；Practice 是模擬撮合；9 月可能屬於不同的市場狀態。但這些數據**已經構成統計上的紅旗**，方向和「存活者是雜訊」的假說一致。
- 進場價與模型價的偏差在 −25 到 +1 tick 之間（`runtime/audits/*`；符號慣例沒有記載在文件中，因此不據此評估滑價）。

---

## 8. Q7：總體判定

### 8.1 判定

**以目前的實作方式，方法有根本缺陷（flawed as practiced）；只有經過根本重構，才可能達到「修正後可行」。**

「LLM 生成假說＋確定性機器閘門」這個概念本身並非不可能：機器閘門、因果沙箱與共用執行引擎都是可以保留的資產。問題出在三點：(a) 實際交易的路線繞過了自己的統計閘門；(b) 假設空間是沒有先驗的 OHLCV 模式空間，又在全樣本上被適應性搜尋了好幾萬次；(c) 唯一真正的驗證（forward）既沒有檢定力，又已經停擺。目前沒有任何證據顯示存在 alpha，而且 Forward 的初步結果與回測有顯著矛盾。

### 8.2 五大具體弱點

1. **部署路線沒有做多重檢定**：至少 2.3 萬（全域約 4–6 萬）個策略，卻 `attempt_count=1`、DSR 的 N=1、PBO 無法計算；用合理的 N 重算後，0／132 通過。
2. **全樣本適應性窺探，沒有任何物理 holdout**：持續記憶的 agent 看著全期 PF 迭代 v1–v5、在 5 個 Target 中挑最佳、閘門定義在回合之間鬆綁。
3. **雙軌治理**：嚴格路線產出為 0，部署的是不受治理的 Prompt Lab 策略和自己標成 unverified／quarantined／不可重現的 legacy 模型；MCL 在治理文件中被定為 diagnostic-only，卻被另外授權進 Practice。
4. **LLM 構想沒有先驗資訊，也沒有基準比較**：共同骨架是突破加過濾器，名稱是隱喻，出現同名異殼與逐筆相同的交易；從來沒有和簡單突破、ORB 或隨機進場在相同出場規則下比較。
5. **檢定力與資料問題**：有效樣本約 5 年、每個策略 80–200 筆；150-session forward 對單一策略沒有檢定力，又沒有執行；B-ADJ 比率扭曲（MCL 0.43 倍、早期最多 33 口而 live 上限 15 口）；各階段停損下限不一致（50 vs 75 bps）；Forward 已呈現 p≈0.006 的背離，而且服務停擺。

（附帶：複雜度成本，包括 33.6 萬行工具程式、188 個 schema、165 個目錄共 8.6 GB、118 個 failed unit；工程資源嚴重偏向 meta 基礎設施。）

### 8.3 健全版本至少需要什麼

1. **先封存 holdout**：把最後 18–24 個月切出來，讓 agent 在物理上讀不到，只允許一次性評估；agent 只能看到 discovery 窗口的指標。
2. **全域單一試驗計數器**：涵蓋所有節點、Target、版本與 scope，並以這個計數驅動 DSR、Hansen SPA／White RC、Romano-Wolf stepdown，以及在**整個候選池**上計算 PBO。
3. **小而有先驗的假設空間**：每個假說要附可證偽的經濟機制，例如流動性提供者的庫存、開盤或收盤的機構流量、總經公告、跨市場領先落後；同時擴充資訊集（L1／L2、跨商品、期限結構、事件日曆）。
4. **基準比較**：每個候選都必須在相同執行規則下打敗「Donchian／ORB 突破」「隨機進場＋相同出場」「時段 drift」。
5. **在組合層級做檢定**：先把弱訊號池化或集成，固定組合成員，用事先寫好的停止規則（例如 SPRT 或固定 N 筆）在 forward 做單一檢定；中途不得換人。
6. **資料與執行一致**：百分比特徵改用原始合約價或 ratio-adjusted 資料；screen、validation 與 live 使用同一組停損下限與口數上限。
7. **治理精簡**：保留 hash／ledger／沙箱這些核心，把投入的工程時間改花在統計有效性與資料正確性上。

---

## 9. 可轉移到其他量化流派的教訓

研究產出受限於輸入資料的資訊含量與假說的先驗強度，而不是生成的吞吐量。單一商品、日內 OHLCV 的模式空間先驗很弱；趨勢追蹤與 carry 背後有數十年、跨資產的風險溢酬證據，可以用「很多個獨立賭注」取得檢定力，這是本專案最欠缺的東西（廣度比深度重要）。不論是 stat-arb 的配對搜尋還是 ML 的超參數搜尋，本質上都是多重檢定：必須計入每一次嘗試、物理封存 holdout，並在組合層級檢定，否則同樣會得到一份平滑但只是雜訊的權益曲線。越接近高頻（造市、短週期 stat-arb），用 bar 級 stop-first 撮合模擬就越不夠，必須做 tick／L2 排隊與成交機率的建模。最後，程序完整性是必要條件但不是充分條件：治理的複雜度應該優先投入在真正會讓你賠錢的統計與資料風險上。

---

## 附錄 A：重算方法與數字來源

- 試驗計數：對 `factor_minier_prompt_*_runtime/research_memory/*.memory.v1.json` 的 `attempts[].provisional_tier` 計數，並對 `causal_lineage_id` 去掉版本號後計算不同前綴。
- 驗證結果：`factor_minier_strategy_validation/runs/*/*/export-summary.json`，以及 `qualification/{selection.json,deflated_sharpe.csv,pbo.json}`。
- DSR 重算：沿用 `statistics.py:deflated_sharpe_statistics` 的公式（理論虛無標準差 1/√(T−1)、Euler–Mascheroni 期望最大值、含偏態與峰度修正），只替換 N。
- 重複交易偵測：比對 `source/baseline-trades.csv` 的 session／direction／signal／entry 欄位雜湊，以及 net_r 序列。
- Forward 與回測：`runtime/events.jsonl` 中的 `position_exited.net_pnl_usd`；`router-replay-v3-current-practice-16/accepted_trades.csv` 以 20 萬次 bootstrap 抽 16 筆平均。
- 有效樣本：`mnq_calendar_quality_flags.csv`、`mcl_calendar_quality_flags.csv` 中 `strict_eligible_vendor_safe` 的逐年計數。
- B-ADJ 影響：`segment_offsets.csv` 的首段偏移量；router 的 MCL 逐年進場價中位數與最大口數。
- 治理版產出：`research/MNQ/EXPERIMENT_LEDGER.jsonl` 的 `action`／`stage` 計數。

## 附錄 B：未能驗證或刻意未做的部分

- 遠端 18 個 Prompt 節點的完整試驗數（只能以 batch 編號推估）。
- 沒有執行任何回測，因此「LLM 因子是否勝過簡單突破基準」是**建議的檢定**，不是已完成的結論。
- 舊版 Prompt-only 時期的完整試驗數（只有部分 inventory）。
- Practice 撮合是模擬撮合，未評估真實成交品質。
