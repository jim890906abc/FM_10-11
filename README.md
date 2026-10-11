# FM_10-11 — Factor Minier v3

> 🤖 **AI session 請先讀 [CLAUDE.md](CLAUDE.md)，再讀 [docs/STATUS.md](docs/STATUS.md)。**

第三代 Factor Minier：一套用 AI agent 放大「正確研究方法」的量化策略研發系統，目標是產出 CME 期貨當沖策略組合（勝率 ≥ 65%、扣成本後正期望值、組合每年 ≥ 300 筆）。

## 目前狀態
**P1 開發中**：跨模型對抗審查完成，兩位獨立裁判一致建議「機制優先的研究工廠」，不以改良版 Factor Minier 為核心；使用者已確認 → [ADR-0003](docs/decisions/0003-final-architecture.md)（Accepted）、[審查圖解報告](docs/reviews/2026-10-11-adversarial/report.html)。詳見 [docs/STATUS.md](docs/STATUS.md)。

## 從哪裡開始讀
| 想知道 | 文件 |
|---|---|
| **開發規格／協作／任務** | [SPEC](docs/SPEC.md)、[COLLABORATION](docs/COLLABORATION.md)、[tasks](docs/tasks/README.md) |
| 目標與限制 | [docs/GOAL.md](docs/GOAL.md) |
| 現在做到哪、下一步 | [docs/STATUS.md](docs/STATUS.md) |
| 最終架構（已定案） | [ADR-0003](docs/decisions/0003-final-architecture.md)、[ROADMAP v1](docs/ROADMAP.md) |
| 早期設計提案（歷史） | [fm_v3.html](docs/design/fm_v3.html)／[Markdown 版](docs/design/FACTOR_MINIER_V3_DESIGN.md) |
| 為什麼放棄上一代 | [ADR-0001](docs/decisions/0001-retire-factor-minier-v2.md)、[機制評估](docs/research/2026-10-11/factor_minier_mechanism_review.md) |
| 數據在哪、品質如何 | [docs/DATA.md](docs/DATA.md)、[數據核對報告](docs/research/2026-10-11/data_audit_report.md) |
| 對抗審查 | [docs/reviews/2026-10-11-adversarial/](docs/reviews/2026-10-11-adversarial/) |

## 開發環境
```bash
python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"
.venv/bin/ruff check . && .venv/bin/pytest
```

## 取得數據
```bash
python3 scripts/fetch_data.py --list   # 看有哪些
python3 scripts/fetch_data.py MCL      # 下載並驗證一個標的到 data/（不進 git）
```
