# ADR-0003：最終架構（Factor Minier v3）
- 狀態：**Proposed（等待對抗審查與使用者確認）**
- 日期：2026-10-11
- 決策者：使用者（待定）

## 背景
目標見 [GOAL.md](../GOAL.md)。v2 失敗的原因見 [ADR-0001](0001-retire-factor-minier-v2.md)。

## 候選方案
| 方案 | 來源 | 核心 |
|---|---|---|
| C | session-01 提案：[FACTOR_MINIER_V3_DESIGN.md](../design/FACTOR_MINIER_V3_DESIGN.md)、[圖解](../design/fm_v3.html) | 機制驅動（均值回歸、失敗突破、價差回歸、事件反應）× 多合約廣度 × 元標籤 × 嚴格驗證；agent 以無狀態 session + 外部資料庫記憶運作 |
| A | 研究者 A（Fable 5.1 max）盲測方案 | 進行中 |
| B | 研究者 B（Opus 5.5 max）盲測方案 | 進行中 |

初稿參考（Claude Code 命令列跑的，沒有網路查證）：[Fable 初稿](../reviews/2026-10-11-adversarial/outputs/prelim_fable_claude-code_no-web.md)、[Opus 初稿](../reviews/2026-10-11-adversarial/outputs/prelim_opus_claude-code_no-web.md)。兩份初稿都比方案 C 更重視「結構性資金流與排程事件」，並建議把勝率驗收改成「比零 edge 基準高多少」。

## 決定
（待對抗審查完成後填寫：採用的架構、agent 用法、驗證層、數據需求、驗收標準、P1 任務清單。）

## 後果
（待填寫）
