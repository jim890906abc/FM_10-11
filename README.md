# FM_10-11 — Factor Minier v3

> 🤖 **AI session 請先讀 [CLAUDE.md](CLAUDE.md)，再讀 [docs/STATUS.md](docs/STATUS.md)。**

第三代 Factor Minier：一套用 AI agent 放大「正確研究方法」的量化策略研發系統，目標是產出 CME 期貨當沖策略組合（勝率 ≥ 65%、扣成本後正期望值、組合每年 ≥ 300 筆）。

## 目前狀態
**P0 設計定案中**：FM v3 設計提案正在接受跨模型對抗審查（Fable 5.1 與 Opus 5.5，max 推理強度），結論出來後寫成 ADR-0003，才開始實作。詳見 [docs/STATUS.md](docs/STATUS.md)。

## 從哪裡開始讀
| 想知道 | 文件 |
|---|---|
| 目標與限制 | [docs/GOAL.md](docs/GOAL.md) |
| 現在做到哪、下一步 | [docs/STATUS.md](docs/STATUS.md) |
| 設計提案（圖解） | [docs/design/fm_v3.html](docs/design/fm_v3.html)（下載後用瀏覽器開）／[Markdown 版](docs/design/FACTOR_MINIER_V3_DESIGN.md) |
| 為什麼放棄上一代 | [ADR-0001](docs/decisions/0001-retire-factor-minier-v2.md)、[機制評估](docs/research/2026-10-11/factor_minier_mechanism_review.md) |
| 數據在哪、品質如何 | [docs/DATA.md](docs/DATA.md)、[數據核對報告](docs/research/2026-10-11/data_audit_report.md) |
| 對抗審查 | [docs/reviews/2026-10-11-adversarial/](docs/reviews/2026-10-11-adversarial/) |

## 取得數據
```bash
python3 scripts/fetch_data.py --list   # 看有哪些
python3 scripts/fetch_data.py MCL      # 下載並驗證一個標的到 data/（不進 git）
```
