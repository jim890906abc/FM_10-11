# 數據來源與標的清單（2026-10-11 從使用者的 VM 實測）

目標：取得**成百上千個標的**的 1H K 線，給頸線偵測器大量掃描。所有來源都免費，但除了 Binance 以外都是非官方或有使用限制，請放慢下載速度、可續傳，抓下來就存進 `data/`（不進 git），並在 `data_manifest/` 記錄清單。

## 1. 加密貨幣（最深、最容易，建議 M1 先做）
- **標的清單**：`https://api.binance.com/api/v3/exchangeInfo?permissions=SPOT`。實測 1,375 個交易中的現貨交易對，其中 USDT 計價 506 個。
- **批次歷史（優先用）**：`https://data.binance.vision/data/spot/monthly/klines/<SYMBOL>/1h/<SYMBOL>-1h-<YYYY>-<MM>.zip`。實測 BTCUSDT 2023-01 有 744 根。官方公開的批次檔，**包含已下市的交易對**，可以減少倖存者偏差。目錄列表在 `https://data.binance.vision/?prefix=data/spot/monthly/klines/`。
- **補最新**：`https://api.binance.com/api/v3/klines?symbol=BTCUSDT&interval=1h&startTime=<ms>&limit=1000`。免金鑰；遵守權重限制。
- 欄位：開盤時間（ms）、OHLC、成交量、收盤時間、成交額、筆數、主動買量…（第 1、2 欄是時間與開盤價，依官方文件解析）。歷史從 2017-08 起。
- 建議範圍：USDT 計價、扣掉穩定幣對（例如 USDCUSDT）、日成交額夠大的交易對。

## 2. 外匯、指數與商品 CFD（Dukascopy，歷史最長）
- 每日 1 分 K 檔：`https://datafeed.dukascopy.com/datafeed/<INSTRUMENT>/<YYYY>/<MM0>/<DD>/BID_candles_min_1.bi5`。**月份從 0 開始**（1 月＝00）。實測 EURUSD 2010-01-04、USA500IDXUSD 2015-01-05 都可取得。
- 格式：LZMA 壓縮。每筆 24 bytes，大端序：`int32 秒數偏移（從當天 00:00 UTC）`、`int32 open`、`int32 close`、`int32 low`、`int32 high`、`float32 volume`。價格要除以點數換算：多數外匯 1e5，含 JPY 的貨幣對 1e3，指數與商品依商品而定。**先拿一天的數據對照已知價位驗證比例。**
- 標的命名範例：外匯 `EURUSD`、`USDJPY`、`GBPUSD`（約 50 個主要與交叉盤）；指數 `USA500IDXUSD`、`USATECHIDXUSD`、`DEUIDXEUR`；商品 `XAUUSD`、`XAGUSD`、原油 CFD。完整清單可參考 Dukascopy 網站的歷史數據頁，或用已知名稱逐一試抓。
- 用 1 分 K 自己合成 1H（UTC 整點）。也可以抓 `ASK_candles_min_1.bi5` 估計點差。
- 非官方路徑，使用條款要確認；一天一個檔，請放慢下載。

## 3. 美股、ETF（Yahoo，只有最近約 730 天）
- **標的清單**（官方、免費）：
  - `https://www.nasdaqtrader.com/dynamic/SymDir/nasdaqlisted.txt`：實測 5,630 檔
  - `https://www.nasdaqtrader.com/dynamic/SymDir/otherlisted.txt`：實測 7,667 檔（NYSE、NYSE American、Arca 等）
  - 以 `|` 分隔；排除 `Test Issue=Y`、權證、特別股等；可用 ETF 欄位區分 ETF。
- **1H K 線**：`https://query1.finance.yahoo.com/v8/finance/chart/<SYMBOL>?interval=60m&range=730d`。要帶瀏覽器的 User-Agent。實測 AAPL 從 2023-11 起約 5,100 根（只含美股正規交易時段）。
- 限制：只有最近約 730 天；非官方介面，可能限流或失效；只有現存代號（下市股票不在裡面＝倖存者偏差）；條款限個人使用。

## 4. 台股（Yahoo，只有最近約 730 天）
- **標的清單**（台灣證交所 ISIN 頁，Big5 編碼）：
  - 上市：`https://isin.twse.com.tw/isin/C_public.jsp?strMode=2`（實測 1,097 檔 4 位數代號）
  - 上櫃：`https://isin.twse.com.tw/isin/C_public.jsp?strMode=4`（實測 893 檔）
- **1H K 線**：Yahoo 代號上市加 `.TW`、上櫃加 `.TWO`，例如 `2330.TW`（實測從 2023-10 起約 3,650 根）。
- 一天約 5 根 1H（09:00–13:30），100～300 根約等於 1～3 個月。來回成本約 0.585%（手續費 0.1425% × 2＋賣出證交稅 0.3%），一定要以 R 計。

## 5. 指數、期貨（Yahoo）
- 指數：`^GSPC`、`^NDX`、`^DJI`、`^RUT`、`^TWII`、`^N225`、`^HSI`、`^GDAXI`…
- 連續期貨：`NQ=F`、`ES=F`、`YM=F`、`RTY=F`、`GC=F`、`SI=F`、`CL=F`、`NG=F`、`ZN=F`、`6E=F`…（實測 NQ=F、GC=F 從 2024-05 起）
- 連續期貨有換月跳空，偵測頸線時要小心；建議只當輔助樣本。

## 6. CME 微型期貨（使用者已有的 Databento 數據）
- MNQ、MYM（2019-05 起）、MGC（2016-07 起）、MCL（2021-07 起）的 1 分 K 原始合約檔，在使用者的 Google Drive 備份。下載與驗證工具在 `jim890906abc/FM_10-11` 的 `scripts/fetch_data.py`。
- 1 分 K 合成 1H；用原始合約價，換月日要處理（不要在換月跳空處畫頸線）。
- 全 CME 期貨的 `ohlcv-1h`（2010 起）可由使用者另向 Databento 購買。

## 預估規模
| 類別 | 標的數 | 1H 歷史 |
|---|---|---|
| 加密 | 500～1,375 | 2017 起（含下市） |
| 外匯、指數、商品 CFD | 約 50＋20＋10 | 2003／2010 起 |
| 美股、ETF | 數千（建議先挑流動性前 1,000～2,000） | 約 2 年 |
| 台股 | 約 2,000 | 約 2 年 |
| 指數、連續期貨 | 數十 | 約 2 年 |
| CME 微型 | 4 | 2016／2019 起 |

候選數量會非常多。M2 的目標是約 1,000 個候選，可以先從加密、外匯、美股流動性前段開始。
