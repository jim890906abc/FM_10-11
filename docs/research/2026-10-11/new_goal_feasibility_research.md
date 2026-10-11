# 新目標可行性研究：事實蒐集報告（附來源）

- 撰寫日期：2026-10-11（網頁查證多在 2026-10-10～10-11 進行）
- 範圍：只蒐集事實＋簡單數學推導，**不是**策略建議書；最後的「含意」段落是根據事實所做的推論，會另外標示。
- 方法：先用 web_search/web_fetch。之後工具配額被限流，改用本機 `curl` 直接讀取官方頁面與 robots.txt（只輸出到 stdout，本機沒有寫入任何其他檔案）。arXiv 摘要透過官方 API `export.arxiv.org` 取得（遵守每 3 秒最多 1 次的規定）。
- 標記：**【未驗證】**＝找不到一手來源，或只有第三方說法；**【推論】**＝我自己的推導或計算。
- 所有直接引用都少於 20 字。

---

## 0. 決策重點摘要

1. **Topstep 的限制，大致排除了 tick 級、HFT 和被動掛單造市這條路**：
   - TopstepX API 只能在模擬環境用（Trading Combine、XFA、Practice），**Live Funded Account 不能用 API**。
   - 禁止從 VPS、VPN 或遠端伺服器下單。
   - 明文禁止「利用 SIM 成交的剝頭皮演算法」、「每天數百筆、靠 SIM 排隊優勢的快速交易」，以及「用緊 bracket 或 auto-breakeven 佔 SIM 成交便宜」。
   - 來源：[TopstepX API Access](https://help.topstep.com/en/articles/11187768-topstepx-api-access)、[LFA Parameters](https://help.topstep.com/en/articles/10657969-live-funded-account-parameters)、[Prohibited Trading Strategies](https://help.topstep.com/en/articles/10305426-prohibited-trading-strategies-at-topstep)。
2. **QuantConnect 論壇不能合法大量爬取**：
   - ToS v1.5（2026-10-08）禁止用 robot、spider 或 scraper 存取網站。只能用官方介面（API、Lean CLI、MCP），而 API 沒有論壇端點。
   - 公開的 User Content 權利歸 QuantConnect 公司，不是開源授權。
   - 合法替代：QuantConnect 的 GitHub repo（LEAN、Documentation、Research、Tutorials）都是 Apache-2.0。
   - 其他有合法大量取得管道的：arXiv（API/S3/Kaggle）、Stack Exchange 資料傾印（CC BY-SA）。
3. **論壇或已發表策略的樣本外品質很差**：
   - McLean & Pontiff：報酬在樣本外降 26%，發表後降 58%。
   - Wiecki 等人：888 個 Quantopian 演算法，回測 Sharpe 對樣本外 Sharpe 的解釋力 R² < 0.025。
   - Hou-Xue-Zhang：452 個異常中 65% 過不了 |t|>1.96。
   - 一篇 2026 年預印本：對 LLM 發現的策略做誠實評估（扣除試驗次數）後，全部被否決。
4. **成本**：Topstep 來回成本 MNQ、MES、MYM 各 $1.22，MCL $1.72（含 2026-10-01 起的 CME 調漲），MGC $1.92。
   - 勝率 65% 時，損益兩平所需的報酬風險比 b* = (0.35 + c)/0.65，c 是以 1R 為單位的成本。
   - 例：MNQ 停損 10 點（$20）、來回滑價 1 tick 時，c≈0.086R，b*≈0.67。
5. **樣本數**：在 65% 勝率下，常見的「小目標、大停損」結構（b≈0.7–0.8）每筆期望值只有約 0.05–0.12R。
   - 單一檢定（單尾 α=0.05、檢定力 0.8）需要約 **300–1,400 筆**。
   - 考慮 100 個候選的多重檢定（Bonferroni）需要約 **900–3,700 筆**。
   - 換算成 2–3 年驗證期，每個策略每年約需 **150–1,800 筆**。【推論】
6. **基準率**（Topstep 2025 官方統計）：
   - Trading Combine 通過率 16.8%。
   - 51.8% 的個人曾至少通過一次。
   - Funded 階段的個人中 33.3% 拿到出金。
   - XFA 的個人中只有 0.71% 被升到 Live。
   - 來源：[topstep.com 頁尾](https://www.topstep.com/)。

---

## 1. 論壇／知識爬取：合法性與品質

### 1.1 QuantConnect

| 項目 | 事實 | 來源 |
|---|---|---|
| ToS 版本 | Version 1.5，最後更新 2026-10-08 | [quantconnect.com/terms](https://www.quantconnect.com/terms/) |
| 爬取 | 2.2 條第 (x) 款：禁止用 robot、spider 或其他自動方式存取網站（包括監看或複製內容），除非走官方介面（QuantConnect API、Lean CLI、MCP server）。第 (xvi) 款也禁止用自動化查詢「strip, scrape, or mine data」。只有公開搜尋引擎在 robots.txt 範圍內有可撤銷的許可，而且不得做 cache 或 archive。 | 同上 |
| AI Agent | 2.6(d)：帳號下 AI agent 或腳本的所有行為都算使用者本人的行為。不得指示 agent 做 ToS 禁止的事。 | 同上 |
| 公開內容權利 | 3.2：提交 Public User Content 時，同意其權利歸公司所有（依 2.5）。 | 同上 |
| 文件中的說法 | 「You own all your intellectual property and your code」，程式碼預設私有，除非主動分享到論壇。這和 ToS 3.2 對「公開內容」的說法有張力。 | [Security & IP 文件](https://www.quantconnect.com/docs/v2/cloud-platform/security-and-ip) |
| 舊版條款 | 2017 年論壇貼文引用的舊條款：分享後授予 QC 及其他使用者永久、免權利金、可修改與衍生的授權。 | [論壇 #2778](https://www.quantconnect.com/forum/discussion/2778/sharing-project/) |
| robots.txt（2026-10-11 實抓） | `Disallow: /api`、`/process*`、`Allow: /`，並列出 `forum.sitemap.xml`。robots 技術上允許，但 ToS 另外禁止非搜尋引擎的自動存取。 | https://www.quantconnect.com/robots.txt |
| 官方 API | API Reference 的章節只有 account、authentication、backtest、compile、file、lean-version、live、project、reports 等，**沒有論壇端點**。 | [API Reference](https://www.quantconnect.com/docs/v2/cloud-platform/api-reference) |
| 資料外流 | 禁止把平台資料匯出到平台外（包括經由 log、Object Store、API、MCP、AI agent）。 | [Security & IP](https://www.quantconnect.com/docs/v2/cloud-platform/security-and-ip) |
| 合法開源替代 | GitHub 上 `QuantConnect/Lean`、`Documentation`、`Research`、`Tutorials` 都是 **Apache-2.0**。Documentation repo 約 1.5 GB，本機磁碟只剩約 5 GB，要注意。 | GitHub API（2026-10-11 查詢）；[lean.io](https://www.lean.io/) |

**結論（事實層面）**：論壇上分享的演算法**不是**開源授權。大量爬取違反現行 ToS，可能導致終止帳號；如果牽涉平台資料，還可能被求償。

### 1.2 其他高訊號來源

| 來源 | 合法大量取得管道 | 爬取限制 | 授權 | 來源 |
|---|---|---|---|---|
| **arXiv（q-fin）** | 有：官方 API、OAI-PMH 抓 metadata；全文可走 AWS S3 或 Kaggle | API 每 3 秒最多 1 次、只能單一連線；網站 robots 設 crawl-delay 15，並宣告「indiscriminate automated downloads」不允許 | metadata 可商業或非商業再用；全文授權依論文而定 | [API ToU](https://info.arxiv.org/help/api/tou.html)、[Bulk Data](https://info.arxiv.org/help/bulk_data/index.html)、[OAI](https://info.arxiv.org/help/oa/index.html)、arxiv.org/robots.txt |
| **Quant StackExchange** | 有：官方資料傾印。2024 年起改在 SE 網站下載，下載前要聲明不用於訓練 LLM。社群在 archive.org 有鏡像，例如 2025-09-30 版的 `quant.stackexchange.com.7z` ≈ 60.5 MB | robots.txt（2026-10-11 從本機抓）為 `Content-signal: search=no, ai-train=no` + `Disallow: /`。可能依 UA 或 IP 而不同，**未交叉驗證** | 使用者內容是 CC BY-SA。有評論指出 CC BY-SA 不允許下游附加限制，SE 回應只是「politely」請求 | [ArchiveTeam](https://wiki.archiveteam.org/index.php/Stack_Exchange)、[DevClass 2024](https://devclass.com/2024/07/30/stack-exchange-restricts-access-to-dump-of-user-contributed-data-as-critics-complain-license-permits-reuse-for-any-purpose/)、[Feep blog](https://search.feep.dev/blog/post/2025-02-20-state-of-stackexchange)、archive.org metadata API |
| **r/algotrading（Reddit）** | 正在關閉：根據 2026-10-01 報導，2026-10-31 起不再受理新的公開 API 申請，舊版公開 data API 2027-03 結束，RSS 將退役 | robots.txt 對所有 UA `Disallow: /`，並指向 Public Content Policy | Reddit 政策限制 | reddit.com/robots.txt、[MediaPost](https://www.mediapost.com/publications/article/418430/reddit-ending-data-scraping-will-keep-existing-ag.html) |
| **SSRN** | 沒有大量 API | ToS 要求使用者保證不發送重複或自動化查詢。所有權利（包括 TDM 與 AI 訓練）保留，開放取用論文除外。robots 封鎖 GPTBot、ChatGPT-User、Google-Extended，其他 UA crawl-delay 5 | 版權屬 Elsevier 或作者 | [SSRN ToU](https://www.ssrn.com/index.cfm/en/terms-of-use/)、papers.ssrn.com/robots.txt |
| **Elite Trader** | 沒有 API 或傾印 | robots 允許 `/`（部分路徑除外）。Terms 頁沒找到明文禁止爬取的條款 | 投稿即授予網站免權利金授權；著作權仍需尊重 | [ET Terms](https://www.elitetrader.com/et/help/terms/)、elitetrader.com/robots.txt |
| **Quantpedia** | 付費產品，沒有公開傾印 | ToS：未經書面同意，不得複製、鏡像或散布網站內容 | 專有 | [Quantpedia ToS](https://quantpedia.com/terms-of-service/) |
| **Wilmott 論壇** | 沒有 | robots.txt 回傳 404（2026-10-11）；頁尾聲明版權屬 Wilmott Electronic Media | 專有 | forum.wilmott.com |
| **NuclearPhynance** | — | 2026-10-11 從本機無法連線（HTTP 000）→ **【未驗證】** | — | — |

**合法大量取得**：arXiv、Stack Exchange 傾印、QuantConnect GitHub repo（Apache-2.0）。
**明確禁止或高風險**：QuantConnect 網站、SSRN、Quantpedia、Reddit。

> 不構成法律意見。CC BY-SA 內容建語料庫自用時需署名；若再散布衍生物需相同授權。

### 1.3 已發表／論壇策略的實證品質

- **McLean & Pontiff（2016, JF）**：研究 97 個橫斷面預測變數。投組報酬在樣本外**降 26%**，發表後**降 58%**。[Wiley](https://onlinelibrary.wiley.com/doi/abs/10.1111/jofi.12365)、[SSRN](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2156623)
- **Wiecki, Campbell, Lent, Stauth（2016, J. Investing）**：888 個 Quantopian 演算法，每個至少有 6 個月樣本外資料。
  - 回測 Sharpe 對樣本外績效的預測力很低（**R² < 0.025**）。
  - 回測做得越多，回測和樣本外的落差越大，這是過度擬合的證據。
  - 用非線性機器學習結合多種特徵，可把 R² 提高到 0.17。
  - 來源：[Semantic Scholar](https://www.semanticscholar.org/paper/All-That-Glitters-Is-Not-Gold:-Comparing-Backtest-a-Wiecki-Campbell/b028c2d0b2145e85d543fb21ad3fcf896c932ab5)、[Quantopian 貼文](https://www.quantopian.com/posts/q-paper-all-that-glitters-is-not-gold-comparing-backtest-and-out-of-sample-performance-on-a-large-cohort-of-trading-algorithms)
- **Hou, Xue, Zhang（2020, RFS）**：減輕微型股影響後，452 個異常中 **65%** 過不了 |t|=1.96；用多重檢定門檻 2.78 時，失敗率 **82.1%**。[SSRN](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3275496)
- **LLM 策略發現的誠實評估（arXiv 2608.27734，2026 預印本）**：
  - 記錄每次試驗並據此做 deflation。
  - 結果：被動基準通過認證；兩個前沿模型、最多 100 個候選、重複 5 次，**所有 LLM 發現的策略都被否決**。
  - 另外指出：一個故意洩漏未來資訊的 oracle（Sharpe 35）可以完全通過 DSR 和 PBO。所以「工具層面杜絕 look-ahead」和統計校正缺一不可。
  - 來源：[arXiv](http://arxiv.org/abs/2608.27734v1)
- **MNQ 專屬證偽研究（arXiv 2605.04004，2026 預印本，未經同儕審查）**：
  - 資料：947 個交易日的 5 分鐘 OHLCV，2021–2025，用擴張窗口 walk-forward。
  - 14 類動能訊號**沒有一類通過**全部 5 個門檻。
  - 其中 11 類的毛利只有 0.07–1.50 點，低於 2.0 點的摩擦成本下限。
  - ORB 做多 T=0.88，而且各年不穩定。
  - 來源：[arXiv](http://arxiv.org/abs/2605.04004v3)
- **同作者 MNQ 的 LSTM/GBM 研究（arXiv 2605.17724）**：樣本外準確率 50.0–50.9%，基準率 51.8%，不顯著。[arXiv](http://arxiv.org/abs/2605.17724v1)

---

## 2. TopstepX / ProjectX API 與 Topstep 規則

### 2.1 API 技術面（ProjectX Gateway 官方文件）

| 項目 | 事實 | 來源 |
|---|---|---|
| 速率限制 | `POST /api/History/retrieveBars`：每 30 秒 50 次；其他所有端點：每 60 秒 200 次；超過回 HTTP 429 | [Rate Limits](https://gateway.docs.projectx.com/docs/getting-started/rate-limits/) |
| 歷史 K 線 | 單次最多 **20,000 根**；單位有秒、分、時、日、週、月；可選 sim 或 live 資料；文件 sitemap 中**沒有歷史逐筆（tick）端點** | [Retrieve Bars](https://gateway.docs.projectx.com/docs/api-reference/market-data/retrieve-bars)、sitemap.xml |
| 即時資料 | SignalR，分 user hub 和 market hub。可訂閱 `SubscribeContractQuotes`、`SubscribeContractTrades`、`SubscribeContractMarketDepth`，事件為 `GatewayQuote`、`GatewayTrade`、`GatewayDepth`（含 DomType 列舉） | [Realtime](https://gateway.docs.projectx.com/docs/realtime/) |
| 訂單類型 | 1 Limit、2 Market、4 Stop、5 TrailingStop、6 JoinBid、7 JoinAsk | [Order Place](https://gateway.docs.projectx.com/docs/api-reference/order/order-place) |
| Bracket / OCO | `stopLossBracket`、`takeProfitBracket` 以 ticks 指定。帳戶必須切到「Auto OCO Brackets」模式；預設的 Position Brackets 模式下送 bracket 會被拒（errorCode 2） | 同上 |
| 延遲 | **官方沒有公布延遲數字**。第三方行銷文提到「50ms CME data」→ **【未驗證】** | [pickmytrade（第三方）](https://blog.pickmytrade.io/topstepx-2025-review/) |
| API 費用 | $29/月；用 Topstep 代碼 50% 折扣後 $14.50/月，與 Topstep 訂閱分開計費 | [TopstepX API Access](https://help.topstep.com/en/articles/11187768-topstepx-api-access) |
| 行情 | TC 與 XFA 免費提供 Level 1；Level 2（DOM 5–10 檔）$38/月 | [L1/L2 Market Data](https://help.topstep.com/en/articles/8284120-level-1-and-level-2-market-data) |

### 2.2 自動化、VPS、禁止行為（**最關鍵**）

- **VPS、VPN、遠端伺服器**：所有交易活動必須從個人裝置發出；使用 VPS 違反 ToS，可能被停權。私人伺服器只能做資料儲存、研究回測、記錄分析、唯讀儀表板，**不能下單、改單、撤單，也不能放任何能觸及下單端點的自動觸發器**。[TopstepX API Access](https://help.topstep.com/en/articles/11187768-topstepx-api-access)
  - 注意：本機是 **VMware 虛擬機**（`systemd-detect-virt` = vmware）。如果它跑在遠端或主機商那邊，從這裡下單可能違規。如果是自己電腦上的本機 VM，是否算「personal device」需要向 Topstep 確認 → **【未驗證】**
- **Live Funded Account**：API Gateway 是為模擬環境打造的，**LFA 上無法使用自動化策略**。[LFA Parameters](https://help.topstep.com/en/articles/10657969-live-funded-account-parameters)
- **TC 和 XFA 可以自動化，但有條件**：Topstep 不協助設定，程式錯誤或故障不給例外。[TC Parameters](https://help.topstep.com/en/articles/8284197-trading-combine-parameters)
- **禁止策略**（[Prohibited Trading Strategies](https://help.topstep.com/en/articles/10305426-prohibited-trading-strategies-at-topstep)，2026-06-10 版）：
  - account stacking。
  - 使用操縱或濫用平台的「ultra-high speed systems」或大量下單。
  - 「Trading Outside the Best Bid or Offer」（原文定義很短，是否影響掛在 BBO 之外的限價單**需向 Topstep 確認**）。
  - 在重大排程新聞時用滿最大部位。
- **SIM 成交濫用**：利用不真實 SIM 成交的剝頭皮演算法；數百筆快速交易搶 SIM 排隊優勢；利用 SIM 缺少滑價；用緊 bracket 或 auto-breakeven。文中說這類行為通常是「每天數百到數千筆、平均持倉以秒計」。
- **TC、XFA、Practice 都是模擬帳戶**。XFA 被定義為「simulated funded-level account」。[XFA Parameters](https://help.topstep.com/en/articles/8284215-express-funded-account-parameters)、[Practice Account](https://help.topstep.com/en/articles/8284134-practice-account)

### 2.3 帳戶風控參數

| 項目 | 50K | 100K | 150K | 來源 |
|---|---|---|---|---|
| Maximum Loss Limit（以日終餘額向上追蹤，到起始餘額後鎖定；盤中含未實現損益即時監控） | $2,000 | $3,000 | $4,500 | [MLL](https://help.topstep.com/en/articles/8284204-what-is-the-maximum-loss-limit) |
| 最大部位（迷你：微型 = 1:10） | 5 迷你 / 50 微型 | 10 / 100 | 15 / 150 | [TC Parameters](https://help.topstep.com/en/articles/8284197-trading-combine-parameters) |
| Profit Target | $3,000 | $6,000 | $9,000 | [LFA Parameters](https://help.topstep.com/en/articles/10657969-live-funded-account-parameters)（註明與 TC 相同） |
| Daily Loss Limit（TC/XFA 為選配，LFA 自動套用） | $1,000 | $2,000 | $3,000 | [DLL](https://help.topstep.com/en/articles/10490293-daily-loss-limit-in-the-trading-combine-and-express-funded-account) |
| XFA 出金上限（Standard / Consistency） | $2,000 / $3,000 | $3,000 / $4,000 | $5,000 / $6,000 | [Payout Policy](https://help.topstep.com/en/articles/8284233-topstep-payout-policy) |

- **TC 一致性目標**：最佳單日應低於 Profit Target 的 55%，否則一致性目標會提高。最少兩天可以通過。[TC Parameters](https://help.topstep.com/en/articles/8284197-trading-combine-parameters)
- **XFA 出金條件**：
  - Standard：5 個獲利 ≥$150 的交易日。
  - Consistency：至少交易 3 天，且最大單日獲利 ÷ 總淨利 ≤ 40%。
  - 分潤 90/10，最多同時持有 5 個 XFA。
- **時間**：日內交易制，每個工作日 15:10 CT 前必須平倉，17:00 CT 重新開盤；15:08 CT 起風控開始強平。[Trading hours](https://help.topstep.com/en/articles/8284206-when-and-what-products-can-i-trade)
  - 2:00–3:00 ET 的 overnight drift 時段落在 Topstep 交易日內，可以交易。【推論】
- **Topstep 自述**：超過 63% 的交易者曾在單一天內輸掉帳戶。[DLL](https://help.topstep.com/en/articles/10490293-daily-loss-limit-in-the-trading-combine-and-express-funded-account)
- **Practice 帳戶**：150K、最多 15 口、可免費重置。[Practice](https://help.topstep.com/en/articles/8284134-practice-account)

---

## 3. 逐筆／訂單流資料

### 3.1 Databento GLBX.MDP3 價格

**歷史資料單價（$/GB，按用量計費）**，取自 [GLBX.MDP3 頁面](https://databento.com/datasets/GLBX.MDP3)內嵌資料（2026-10-11）：

| Schema | 歷史 $/GB | 即時單價（僅供參考；CME 即時已改訂閱制） |
|---|---|---|
| MBO (L3) | 1.80 | 2.16 |
| MBP-1 (L1) | 1.80 | 2.16 |
| MBP-10 (L2) | 0.50 | 0.60 |
| TBBO | 28 | 33.6 |
| Trades | 28 | 33.6 |
| BBO-1s / 1m | 18 | 21.6 |
| OHLCV-1s / 1m | 70 | 84 |
| OHLCV-1h / 1d | 190 | 228 |

**訂閱方案**：

- Standard **$199/月**（2026-06-22 起；舊訂戶 $179 可沿用 12 個月）、Plus $1,750、Unlimited $4,500。[Databento blog 2026-05-29](https://databento.com/blog/updates-to-subscription-pricing)
- CME 即時資料自 **2025-04-16** 起不再提供按用量計費，必須訂閱；歷史資料仍可按用量購買。[blog 2025-04-16](https://databento.com/blog/introducing-new-cme-pricing-plans)
- 所有方案都含無限即時資料，並附送部分歷史資料（附送量依 schema 而定）。[blog 2024-12](https://databento.com/blog/upcoming-changes-to-pricing-plans-in-january-2025)
- Databento roadmap 頁提到 L2/L3（MBP-10/MBO）已從 Standard 方案拿掉，也就是即時 L2/L3 需要 Plus 以上 → 應以 pricing 頁確認。[roadmap](https://roadmap.databento.com/b/n0o5prm6/feature-ideas/security-master)
- CME 涵蓋從 2010-06 起，包含 L2/L3（Databento 在 ET 的贊助貼文）。[Elite Trader](https://www.elitetrader.com/et/threads/databento-l2-and-l3-mbo-cme-historical-data-now-available-for-14-years.382608/)
- 新用戶有 **$125 免費額度**。[databento.com/pricing](https://databento.com/pricing)

**每日資料量**：

- **【未驗證】** 找不到 MNQ、MES、MCL 每日筆數的一手公開數據。
- **【推論】** DBN 每筆記錄大小（由 [databento/dbn](https://github.com/databento/dbn) 的結構欄位推算）：MBO 56 B、Trades 48 B、MBP-1/TBBO 80 B、MBP-10 368 B、OHLCV 56 B。成本 ≈ 筆數 × 記錄大小 × $/GB。
- 示意（假設值，非實測）：如果 MNQ 一天約 50 萬筆成交，trades 約 24 MB/日（≈$0.67/日），TBBO 約 40 MB/日（≈$1.1/日）。MBP-1 和 MBO 的事件數通常比成交數高一到兩個數量級。
- **正確做法**：用 Databento 免費的 `metadata.get_billable_size` / `metadata.get_cost` 先取得精確報價（需要 API key；本次沒有執行）。

### 3.2 免費或便宜的替代

- **TopstepX API 本身**：歷史資料只有 K 線（最小到 1 秒），沒有歷史 tick。可以在**個人裝置**上自己錄即時的 Quote、Trade、Depth（Depth 需要 L2 $38/月）。Topstep 也明文允許私人伺服器做「歷史資料儲存」。[ProjectX docs](https://gateway.docs.projectx.com/docs/realtime/)、[TopstepX API Access](https://help.topstep.com/en/articles/11187768-topstepx-api-access)
- **NinjaTrader**：Market Replay 歷史伺服器只保留約 **90 天**。[NT 論壇](https://forum.ninjatrader.com/forum/ninjatrader-8/platform-technical-support-aa/1070646-market-replay-data)
- **Databento $125 額度**：只買 trades 或 TBBO 的少量月份，足以實測價差和排隊動態（見 3.1 的估算）。【推論】

---

## 4. 散戶剝頭皮的執行現實

### 4.1 成本（Topstep 官方，來回）

| 商品 | 每 tick 價值 | Topstep 來回成本 | 來源 |
|---|---|---|---|
| MNQ | 0.25 點 × $2 = $0.50 | $1.22 | [CME MNQ](https://www.cmegroup.com/markets/equities/nasdaq/micro-e-mini-nasdaq-100.html)、[Topstep fees](https://help.topstep.com/en/articles/8284213-topstepx-commissions-and-fees) |
| MES | $1.25（CME 標準規格，**本次未重新抓取**） | $1.22 | 同上 |
| MYM | $0.50（同上） | $1.22 | 同上 |
| MCL | $1.00（同上） | $1.72（CME 交易所費 2026-10-01 起每邊 $0.50→$0.60） | 同上 |
| MGC | $1.00（同上） | $1.92 | 同上 |

- 成本組成：微型合約佣金 $0.50 來回 + 交易所費 + NFA $0.02。以 MES 為例：交易所費 $0.70 + 佣金 $0.50 + NFA $0.02 = $1.22。

### 4.2 價差與排隊

- **MNQ 價差通常 1 tick、MES 通常 1 tick**：**【未驗證】**，沒有找到一手統計。可以用 Databento TBBO 或 MBP-1 少量購買後自行量測。
- **Moallemi & Yuan**：對大 tick 資產，排隊位置的價值可以和買賣價差同一個量級，包含逆選擇隨排隊位置增加的效應。[SSRN](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2996221)、[PDF](https://moallemi.com/ciamac/papers/queue-value-2016.pdf)
  - MNQ、MES 屬於大 tick 合約，散戶排在隊尾的限價單，期望價值可能被逆選擇吃掉。【推論】
- **TopstepX 的 TC 和 XFA 是 SIM 撮合**：被動單的成交會依 SIM 規則判定，Topstep 也明文禁止利用 SIM 排隊優勢。所以在 TopstepX 上「看起來可行」的被動剝頭皮，**無法代表真實市場的可行性**。【推論，依 §2.2】

### 4.3 延遲

- CME 主撮合引擎在 **CyrusOne Aurora I**。文中提到另一個芝加哥地點，光纖單程至少 287 µs，延遲較高、時間戳較不確定。[Databento blog](https://databento.com/blog/cme-colocation)
- TopstepX 要求從個人裝置經網際網路連到 ProjectX，再到（SIM）撮合。**官方沒有公布延遲數字** → **【未驗證】**。一般家用網路到芝加哥的 RTT 是數十毫秒，屬常識性推估，**未驗證**。

### 4.4 HFT 與速度的證據

- **Baron, Brogaard, Hagströmer, Kirilenko**：
  - 在 E-mini S&P 500 中，HFT 營收集中在少數最快的公司；**相對延遲**能解釋績效的大部分差異，colocation 升級後績效改善。
  - 新進者較不賺錢，也較容易退出。
  - 2014 年 CFTC 版本：中位 HFT 年化 Sharpe 4.3。
  - 來源：[CFTC 版本](https://www.cftc.gov/sites/default/files/idc/groups/public/@economicanalysis/documents/file/oce_riskandreturn0414.pdf)、[2017 版本](https://www.cb.cityu.edu.hk/ef/doc/GRU/HFT%202017/Brogaard_HFT_risk_return_20170825.pdf)

### 4.5 訂單流失衡（OFI）的可預測期間

- **Cont, Kukanov, Stoikov（2014）**：用 NYSE TAQ 的 50 檔股票，發現短時間內價格變動主要由 OFI 驅動，兩者呈線性關係，斜率與市場深度成反比。這是**同期**解釋，不是預測。[arXiv 1011.6402](https://arxiv.org/abs/1011.6402)
- **E-mini S&P 500，1 秒頻率 SVAR（arXiv 2508.06788）**：衝擊**在約一秒內幾乎完全消散**；重大總經新聞時價格衝擊上升。[arXiv](http://arxiv.org/abs/2508.06788v4)
- **Cont, Cucuringu, Zhang（arXiv 2112.13213）**：落後的跨資產 OFI 能改善未來報酬預測，但主要出現在短期，而且**很快衰減**。[arXiv](http://arxiv.org/abs/2112.13213v4)
- **Kolm, Turiel, Westray（2023, Math. Finance）**：對 115 檔 Nasdaq 股票，用訂單流輸入的深度學習可以預測高頻報酬（屬 HFT 尺度）。[SSRN](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3900141)
- **結論【推論】**：OFI 的可預測性主要在次秒到數秒的尺度。在散戶延遲、SIM 撮合，加上 Topstep 禁止秒級剝頭皮的條件下，沒有證據顯示扣除成本後能被利用。

---

## 5. 高勝率（≥65%）策略族與偏態取捨

### 5.1 自然具有高勝率的結構

常見的是「小目標、大停損」的均值回歸：VWAP 回歸、淡化開盤極值、缺口回補，以及其他類似賣出選擇權的報酬結構。這類結構的 b<1，報酬分配**負偏**。【推論；這是勝率與 b 的數學關係，見 5.3】

### 5.2 實證

- **風險溢酬與負偏**：Lempérière 等人發現各種風險溢酬策略（股票、Fama-French、FX carry、Short Vol、債券、信用）的 Sharpe，大致和其**負偏度**呈線性關係。趨勢追蹤是例外，同時有正偏和正報酬。[arXiv 1409.7720](http://arxiv.org/abs/1409.7720v3)
- **日內動能**：Gao, Han, Li, Zhou（2018, JFE）用 SPY 1993–2013，發現開盤第一個半小時的報酬能預測最後半小時。高波動、高量、衰退期與重大新聞日效果更強。[SSRN](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2440866)、[JFE](https://www.sciencedirect.com/science/article/abs/pii/S0304405X18301351)
  - 工作論文版提到合併預測因子的 R² 只有 3.3%（[PDF 鏡像](https://c.mql5.com/forextsd/forum/173/intraday_momentum_-_the_first_half-hour_return_predicts_the_last_half-hour_return.pdf)）。
  - 每天只有約一筆交易機會。【推論】
- **Overnight drift**：Boyarchenko, Larsen, Whelan 發現，1998–2019 年最大的正報酬集中在美東 2–3 a.m.（歐洲開盤），年化約 **3.6%**。[NY Fed/CBS](https://research.cbs.dk/en/publications/the-overnight-drift-in-us-equity-returns/)、[Liberty Street](https://libertystreeteconomics.newyorkfed.org/tag/overnight-drift/)
- **ORB**：Zarattini, Barbon, Aziz 的結果是**美股「stocks in play」**，不是期貨。[SSRN](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=4729284)
  - 在 MNQ 上，ORB 做多 walk-forward 失敗（T=0.88）。[arXiv 2605.04004](http://arxiv.org/abs/2605.04004v3)
- **MNQ 的 VVG 日分類**：分類觸發日 77.6% 會從日內高點回落，但每年只有約 10 天，方向性設定全數失敗。[arXiv 2605.11423](http://arxiv.org/abs/2605.11423v3)
- **「≥65% 勝率的期貨日內策略」**：找不到可信的公開、經同儕審查的 MNQ、MCL、MGC、MYM 實證 → **【未驗證】**

### 5.3 損益兩平數學【推論】

- 以 1R = 停損金額為單位：**EV = p·b − (1−p) − c**，c = 來回成本 ÷ 停損金額。
- 兩平條件：**b\* = (1−p+c)/p**；或在給定 b 時，兩平勝率 **p₀ = (1+c)/(1+b)**。
- p = 0.65 時：

| c | 0 | 0.02 | 0.05 | 0.10 | 0.15 | 0.20 | 0.30 |
|---|---|---|---|---|---|---|---|
| b* | 0.538 | 0.569 | 0.615 | 0.692 | 0.769 | 0.846 | 1.000 |

**各商品的 b\***：成本 = Topstep 費用 + 來回滑價（1 tick 或 2 ticks 兩種假設）

| 商品 | 停損 | 滑價 1 tick：c / b* | 滑價 2 ticks：c / b* |
|---|---|---|---|
| MNQ | 10 點 $20 | 0.086 / 0.67 | 0.111 / 0.71 |
| MNQ | 20 點 $40 | 0.043 / 0.60 | 0.055 / 0.62 |
| MNQ | 40 點 $80 | 0.021 / 0.57 | 0.028 / 0.58 |
| MES | 4 點 $20 | 0.123 / 0.73 | 0.186 / 0.82 |
| MES | 8 點 $40 | 0.062 / 0.63 | 0.093 / 0.68 |
| MYM | 20 點 $10 | 0.172 / 0.80 | 0.222 / 0.88 |
| MYM | 50 點 $25 | 0.069 / 0.64 | 0.089 / 0.68 |
| MCL | 10 tick $10 | 0.272 / 0.96 | 0.372 / 1.11 |
| MCL | 20 tick $20 | 0.136 / 0.75 | 0.186 / 0.82 |
| MCL | 40 tick $40 | 0.068 / 0.64 | 0.093 / 0.68 |
| MGC | $2 $20 | 0.146 / 0.76 | 0.196 / 0.84 |
| MGC | $5 $50 | 0.058 / 0.63 | 0.078 / 0.66 |

- **重點**：停損很窄（剝頭皮）時，成本佔 R 的比例急升。MCL 停損 10 ticks 時，勝率 65% 也需要 b≈1 才能兩平。
- 尾部風險：50K 帳戶的 MLL 只有 $2,000，負偏策略的單日尾部虧損直接威脅帳戶。

---

## 6. 樣本數與多重檢定【推論，常態近似】

**設定**：H₀ 為 p = p₀（兩平勝率），H₁ 為 p = 0.65；單尾 α = 0.05，檢定力 0.8。另外用每筆損益平均值的 t 檢定（n = ((z_α+z_β)·σ/μ)²）交叉核對。

| b | c | p₀ | 每筆 EV | n（勝率檢定） | n（均值，單尾） | n（均值，雙尾） | n（Bonferroni K=100） |
|---|---|---|---|---|---|---|---|
| 0.6 | 0.05 | 0.656 | ≤0 | 期望值為負 | — | — | — |
| 0.7 | 0.05 | 0.618 | 0.055R | 1,378 | 1,344 | 1,706 | 3,712 |
| 0.7 | 0.10 | 0.647 | 0.005R | ~163,000 | — | — | — |
| 0.8 | 0.05 | 0.583 | 0.120R | 331 | 317 | 402 | 875 |
| 0.8 | 0.10 | 0.611 | 0.070R | 958 | 931 | 1,181 | 2,569 |
| 1.0 | 0.05 | 0.525 | 0.250R | 96 | 91 | 115 | 249 |
| 1.2 | 0.05 | 0.477 | 0.380R | 51 | 48 | 60 | 131 |

**換算成每年筆數**（2–3 年驗證窗）：

- b = 0.8、c = 0.05 的單一策略需要約 317–402 筆，即每年約 **110–200 筆**。
- 若候選有 100 個，需要約 875 筆，即每年約 **290–440 筆**。
- b = 0.7 的情況，每年需要 **450–1,800+ 筆**。

**目前前測 16 筆的資訊量**：16 筆中 8 勝時，95% Wilson 信賴區間約為 [0.28, 0.72]，幾乎沒有資訊。300 筆、勝率 65% 時約為 [0.59, 0.70]。

**試驗次數造成的門檻**：K 次獨立試驗的最大 Sharpe 期望值（Bailey & López de Prado 的公式），換算成每筆 Sharpe 門檻：

| 試驗次數 K | n = 300 筆 | n = 1,000 筆 |
|---|---|---|
| 10 | 0.091 | 0.050 |
| 100 | 0.146 | 0.080 |
| 1,000 | 0.188 | 0.103 |

- 對照：b = 0.8、c = 0.05、p = 0.65 的策略，每筆 Sharpe 只有 0.14。換句話說，在 1,000 次試驗、300 筆的條件下，**真實優勢也無法和運氣區分**。

**參考文獻**：

- Bailey & López de Prado，**Deflated Sharpe Ratio**（JPM 2014）：[SSRN 2460551](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2460551)、[PDF](https://www.davidhbailey.com/dhbpapers/deflated-sharpe.pdf)
- Bailey, Borwein, López de Prado, Zhu，**Probability of Backtest Overfitting（CSCV）**（J. Computational Finance）：[SSRN 2326253](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2326253)、[eScholarship](https://escholarship.org/uc/item/4w1110bb)
- 多重檢定 t 門檻 2.78（Hou-Xue-Zhang）：[SSRN](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3275496)

---

## 7. 小型／自營交易者的基準率

- **Topstep 2025 官方統計**（[topstep.com](https://www.topstep.com/) 頁尾，2026-10-11 抓取）：
  - (a) 所有啟動的 Trading Combine 中，16.8% 完成。
  - (b) 51.8% 的個人至少有一次晉級 Funded。
  - (c) Funded 階段的個人中，33.3% 拿到出金。
  - (d) XFA 的個人中，0.71% 被升到 Live。
- **Chague, De-Losso, Giovannetti**：巴西股指期貨日內交易者中，堅持超過 300 個交易日的人 **97% 虧損**，只有 **1.1%** 賺超過最低工資。[SSRN 3423101](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3423101)、[作者頁](https://sites.google.com/site/bcaragiovannetti/home)
- **業界二手統計**（可信度較低）：
  - The Funded Trader 執行長稱，只有 1–2% 的客戶拿到出金。[Finance Magnates](https://www.financemagnates.com/forex/only-1-in-20-traders-pass-prop-firm-challenges-reports-the-funded-trader/)
  - FPFX 的多家公司資料：約 7% 的交易者拿到出金。（[il.ly 彙整](https://il.ly/blog/prop-firm-pass-rates)，**未取得一手報告**）
- **以 bot 在 Topstep 獲利的公開、可驗證案例**：沒找到 → **【未驗證】**

---

## 8. 無法驗證或待確認清單

1. MNQ、MES、MCL、MGC 的典型買賣價差和 1 tick 佔比，以及每日 trades、MBP-1、MBO 筆數和資料量（建議用 Databento 免費的 metadata API 或少量 TBBO 實測）。
2. TopstepX、ProjectX 的實際下單和行情延遲；SIM 撮合規則細節（限價單何時算成交、排隊模型）。
3. 「Trading Outside the Best Bid or Offer」條款的精確意涵；本機 VMware VM 是否算「personal device」。
4. Databento Standard 方案對 CME 附送多少歷史資料（第三方說「seven years」，**未驗證**），以及即時 L2/L3 是否排除在 Standard 外（來自 roadmap 頁）。
5. NuclearPhynance 的條款（無法連線）；quant.stackexchange robots.txt 是否因 UA 或 IP 而不同。
6. MES、MYM、MCL、MGC 的 tick 價值是 CME 標準規格，本次沒有重新抓取（CME 網站回 403）。
7. 是否有可信的 ≥65% 勝率期貨日內策略、扣成本後的樣本外實證：沒找到。
8. Baltussen 等人（2021, JFE）期貨日內動能論文：查詢逾時，沒有納入。

---

## 9. 主要來源 URL（依章節）

- **QuantConnect**：https://www.quantconnect.com/terms/ ；https://www.quantconnect.com/docs/v2/cloud-platform/security-and-ip ；https://www.quantconnect.com/forum/discussion/2778/sharing-project/ ；https://www.quantconnect.com/robots.txt ；https://www.quantconnect.com/docs/v2/cloud-platform/api-reference ；https://github.com/QuantConnect/Lean
- **arXiv**：https://info.arxiv.org/help/api/tou.html ；https://info.arxiv.org/help/bulk_data/index.html ；https://info.arxiv.org/help/oa/index.html
- **Stack Exchange**：https://wiki.archiveteam.org/index.php/Stack_Exchange ；https://devclass.com/2024/07/30/stack-exchange-restricts-access-to-dump-of-user-contributed-data-as-critics-complain-license-permits-reuse-for-any-purpose/ ；https://archive.org/details/stackexchange_20250930
- **Reddit**：https://www.reddit.com/robots.txt ；https://www.mediapost.com/publications/article/418430/reddit-ending-data-scraping-will-keep-existing-ag.html
- **SSRN / ET / Quantpedia**：https://www.ssrn.com/index.cfm/en/terms-of-use/ ；https://www.elitetrader.com/et/help/terms/ ；https://quantpedia.com/terms-of-service/
- **ProjectX**：https://gateway.docs.projectx.com/docs/getting-started/rate-limits/ ；https://gateway.docs.projectx.com/docs/api-reference/market-data/retrieve-bars ；https://gateway.docs.projectx.com/docs/api-reference/order/order-place ；https://gateway.docs.projectx.com/docs/realtime/
- **Topstep**：https://help.topstep.com/en/articles/11187768-topstepx-api-access ；https://help.topstep.com/en/articles/10305426-prohibited-trading-strategies-at-topstep ；https://help.topstep.com/en/articles/8284197-trading-combine-parameters ；https://help.topstep.com/en/articles/8284204-what-is-the-maximum-loss-limit ；https://help.topstep.com/en/articles/10490293-daily-loss-limit-in-the-trading-combine-and-express-funded-account ；https://help.topstep.com/en/articles/8284215-express-funded-account-parameters ；https://help.topstep.com/en/articles/10657969-live-funded-account-parameters ；https://help.topstep.com/en/articles/8284213-topstepx-commissions-and-fees ；https://help.topstep.com/en/articles/8284120-level-1-and-level-2-market-data ；https://help.topstep.com/en/articles/8284206-when-and-what-products-can-i-trade ；https://help.topstep.com/en/articles/8284233-topstep-payout-policy ；https://www.topstep.com/
- **Databento**：https://databento.com/datasets/GLBX.MDP3 ；https://databento.com/blog/updates-to-subscription-pricing ；https://databento.com/blog/introducing-new-cme-pricing-plans ；https://databento.com/blog/cme-colocation
- **文獻**：https://onlinelibrary.wiley.com/doi/abs/10.1111/jofi.12365 ；https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3275496 ；http://arxiv.org/abs/2608.27734 ；http://arxiv.org/abs/2605.04004 ；https://arxiv.org/abs/1011.6402 ；http://arxiv.org/abs/2508.06788 ；http://arxiv.org/abs/2112.13213 ；https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3900141 ；https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2996221 ；https://www.cftc.gov/sites/default/files/idc/groups/public/@economicanalysis/documents/file/oce_riskandreturn0414.pdf ；http://arxiv.org/abs/1409.7720 ；https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2440866 ；https://research.cbs.dk/en/publications/the-overnight-drift-in-us-equity-returns/ ；https://papers.ssrn.com/sol3/papers.cfm?abstract_id=4729284 ；https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2460551 ；https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2326253 ；https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3423101
