# CLAUDE.md — lester

> 給所有 AI session（Claude Code 本機／雲端、Codex、Agent Hub）的開工說明。

## 這個專案在做什麼
多標的 **1H 頸線突破**（使用者的留倉策略）：程式掃大量標的找候選 → LLM 判讀曖昧的型態品質 → 用使用者的盲標校準 → 在保留組上看績效。

## 開工流程
1. 讀本檔 → [docs/HANDOFF.md](docs/HANDOFF.md)（背景、決定、交付物、里程碑）→ [docs/SPEC.md](docs/SPEC.md)（規則與定義）→ [docs/DATA_SOURCES.md](docs/DATA_SOURCES.md)（成百上千個標的的 1H 數據來源）→ [docs/STATUS.md](docs/STATUS.md)（進度）。
2. 從 STATUS 的「下一步」開始做；每個里程碑做完都請使用者看過再往下。
3. 不清楚的規則不要猜：寫進 STATUS「待決事項」，問使用者。
4. 結束前更新 STATUS，commit 並 push。

## 硬規則
1. **機密不進 repo**：API key（含 `ANTHROPIC_API_KEY`）只放環境變數。
2. **數據不進 git**：放 `data/`（已忽略）；清單放 `data_manifest/`。
3. **不准前視**：圖表與判讀只能用到訊號 K 棒為止；進場在下一根開盤。
4. **M4 校準完成前，不看任何報酬或績效數字**；調參目標是「和使用者標註一致」。
5. **保留組在校準凍結、事先登記之前不准碰。**
6. 不改使用者的策略規則；不 force-push。

## 環境
```bash
python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"
.venv/bin/ruff check . && .venv/bin/pytest
```
與使用者溝通用繁體中文。
