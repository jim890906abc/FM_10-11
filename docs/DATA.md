# 數據

## 1. 目前有的數據：Google Drive 備份（2026-08-05 製作）
- 位置：[Google Drive 資料夾](https://drive.google.com/drive/folders/1Xcz2stECgwcN6wiT5QoJoF-0AMZ_QV_Q)（4 個 zip，以分段 `.txt` 存放）。
- 檔案清單與每個檔案的 sha256：[data_manifest/drive_backup_20260805.json](../data_manifest/drive_backup_20260805.json)。
- 2026-10-11 驗證：Drive 上的 zip 與本機舊備份逐位元組相同；zip 內 207 個檔案與本機舊數據完全一致。
- 本機（VM）上的舊副本已於 2026-10-11 清理，**Drive 是這批舊數據的唯一來源**。本機只剩 `/home/test/Codex/factor_minier/data/official/MCL/..._quality_v1/` 的 1m／5m／15m，給舊前測服務用，不要動。

### 取得方式
```bash
python3 scripts/fetch_data.py --list
python3 scripts/fetch_data.py MCL                         # 單一標的
python3 scripts/fetch_data.py MNQ --only raw_databento    # 只要原始 DBN
python3 scripts/fetch_data.py --all                       # 全部：約 357 MB 下載、1.36 GB 解壓
```
輸出到 `data/drive_backup_20260805/<SYMBOL>/`（git 忽略），每個檔案都會驗證 sha256。

### 每個標的的內容
| 資料夾 | 內容 |
|---|---|
| `raw_databento/` | Databento GLBX.MDP3 `ohlcv-1m` 原始合約 DBN（`.dbn.zst`）、`metadata.json`、`condition.json`（Databento 的 degraded／missing 日期） |
| `roll_inputs/` | 換月表與合約表（依 TradingView 的換月日期） |
| `tv_daily/` | TradingView `1!` 連續合約日線（只做驗證用） |
| `ny1800_badj/` | 舊系統產生的 B-ADJ 連續 K 棒：1／5／15／30／60 分鐘 CSV，加上 `segment_offsets.csv`、換月係數、日曆品質旗標 |
| `locks/` | 舊系統的數據鎖定與驗證證據 |

DBN 可以用標準函式庫讀：參考 [archive/2026-10-11-session-01/data_audit/dbn.py](../archive/2026-10-11-session-01/data_audit/dbn.py)（約 50 行，不需要 databento 套件）。

## 2. B-ADJ 連續序列的定義（舊系統）
- Session：紐約 18:00 開盤；交易日標籤＝開盤時間所屬的下一個日曆日。
- 換月：TradingView 換月日 D，在 session D 開盤時切換（紐約 D−1 18:00）。
- 調整：加法、收盤對收盤；`原始價 = 調整價 − tv_official_badj_offset`；最後一段偏移為 0。
- 時間戳 `ts_event` 是 bar **開始**時間（UTC）；只有有成交的分鐘才有 bar，不補值。

## 3. 品質核對結果（2026-10-11，[完整報告](research/2026-10-11/data_audit_report.md)）
- B-ADJ 1m ↔ Databento 原始檔：四個標的**逐分鐘 100% 一致**（OHLC、成交量、合約）；5～60 分鐘檔與 1m 重新聚合完全一致。
- ↔ TradingView 日線（假日 session 依 TV 方式合併後）：扣除每段固定偏差後，OHLC 四值全對約 98.7%，收盤全對 99.1～99.5%。
- MGC、MYM 舊歷史和 TV 差一個**固定值**（換月價差取法不同）：MGC 最多 8 tick（2017 前）；MYM 在 2024-03 前差 14～15 點。不影響報酬。
- 剩下對不上的多半是 TV 自己的錯（例如 MNQ 2025-11-20 TV 低點被截斷）。

## 4. 已知問題（必須處理）
| 問題 | 處理 |
|---|---|
| Databento degraded：2020-02-27 下午～02-28、2020-06-30 下午～07-01 開盤 | 標記並排除這些 session |
| MGC 2016～2019 流動性差（RTH 1m 覆蓋 56～90%） | 只用 2020 年後 |
| MCL 上市第一週（2021-07-12～16） | 丟棄 |
| 加法調整扭曲百分比：最早期 adj／raw 比例 MGC 1.58、MNQ 1.44、MYM 1.17、MCL 0.43 | 百分比、ATR 類特徵一律用原始價 |
| 數據只到 2026-06-30 | 需要補到最新（由使用者處理購買） |
| 只有 1 分鐘 OHLCV | 訂單流特徵與滑價校準需要另購逐筆成交／L1 |

## 5. 免費的 1H 數據來源（2026-10-11 從 VM 實測，給多標的型態策略用）
| 來源 | 資產 | 1H 歷史 | 實測結果 | 注意 |
|---|---|---|---|---|
| Binance 公開 API（`/api/v3/klines`） | 加密貨幣現貨 | 2017-08 起 | 可用，1,375 個交易對 | 免金鑰；有速率限制 |
| OKX 公開 API | 加密貨幣 | 數年 | 可用 | 備援 |
| Dukascopy datafeed（1 分 K 檔，自行合成 1H） | 外匯約 50 對、指數與商品 CFD | 2003 年起（外匯） | 可用（EURUSD 2010、US500 2015 皆取得） | 非官方下載路徑；使用條款需確認 |
| Yahoo Finance（非官方 chart API，`interval=60m`） | 美股、ETF、台股（`.TW`）、外匯（`=X`）、指數（`^GSPC`、`^TWII`）、期貨（`NQ=F`）、加密 | **只有最近約 730 天** | 可用（AAPL、2330.TW、EURUSD=X、^GSPC、^TWII、NQ=F、GC=F、BTC-USD） | 非官方、可能限流或失效；只有現存代號（下市股票缺漏＝倖存者偏差）；條款限個人使用 |
| FinMind | 台股 | 免費只有日線 | 日線可用 | 盤中需要付費或 token |
| Stooq | — | — | 小時線被擋 | 不可用 |
| Databento（使用者已有帳號，付費但便宜） | CME 全部期貨 `ohlcv-1h` | 2010 年起 | — | Topstep 實際可交易的標的都在這裡 |

## 6. 未來的數據（待 ADR-0003 決定）
新系統預計從原始 DBN 自行重建連續序列（同時輸出原始價與調整價），擴充更多合約，並加入逐筆成交、L1、跨市場與事件日曆。
