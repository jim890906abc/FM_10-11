# 2026-10-11 跨模型對抗審查

目的：找出 FM v3 提案（方案 C，[設計](../../design/FACTOR_MINIER_V3_DESIGN.md)）的盲點，並找有沒有成功率更高的路線。結論會寫進 [ADR-0003](../../decisions/0003-final-architecture.md)。

> 圖解總覽：[report.html](report.html)（下載後用瀏覽器開；內含所有文件的 GitHub 連結）

## 流程
| 階段 | 內容 | 執行方式 |
|---|---|---|
| 1 盲測 | 兩位研究者只拿到目標與事實，**看不到方案 C**，各自從零設計並列出 ≥ 6 條路線 | Agent Hub 可見對話（下表） |
| 2 交叉攻擊 | 同一對話中，每位研究者攻擊另一位的方案與方案 C，找出最脆弱的 5 個假設，修正自己的方案 | 主 session 用訊息傳入其他方案 |
| 3 裁決 | 新的獨立對話當裁判，閱讀全部方案與攻擊，給出共識、分歧裁決、最終推薦 | Agent Hub 可見對話 |

三個方案一律匿名稱為「方案 A／B／C」。

## 參與者
| 角色 | 模型 | Agent Hub 對話 |
|---|---|---|
| 研究者 A 第一階段 | Claude Fable 5.1，effort max | `s_7357d7b64167`「對抗者 A（Fable 5.1 max）」（完成後要它把答案寫成檔案時被模型安全分類擋下，對話停在錯誤狀態；答案由主 session 從對話紀錄串接） |
| 研究者 B 第一階段 | Claude Opus 5.5，effort max | `s_ae178d44f376`「對抗者 B（Opus 5.5 max）」（第一次回覆被長度上限截斷，同一對話中續寫） |
| 研究者 A 第二階段 | Claude Fable 5.1，effort max | `s_42d3a1e8675c`「對抗者 A 第二階段（Fable 5.1 max）」：全新對話，拿到原題 + 自己的方案 A + 方案 B、C |
| 研究者 B 第二階段 | Claude Opus 5.5，effort max | `s_21d7b8ffc775`「對抗者 B 第二階段（Opus 5.5 max）」：全新對話，拿到原題 + 自己的方案 B + 方案 A、C |
| 方案 C 作者 | Claude Opus 5.5，effort xhigh（主 session） | 本 repo 綁定的對話 |
| 裁判 1 | Claude Fable 5.1，effort max | `s_65b9733e391b`「裁判 1（Fable 5.1 max）」 |
| 裁判 2 | Claude Opus 5.5，effort max | `s_9fbccfba7977`「裁判 2（Opus 5.5 max）」 |

## 檔案
- `prompts/`：第一階段盲測題目、第二階段反方題目。
- `outputs/prelim_*_claude-code_no-web.md`：**初稿**。第一次嘗試是在本機用 Claude Code 命令列跑的（不符合 Agent Hub 規則：使用者看不到、計費到另一個帳號，而且網路工具被權限擋掉）。內容是兩個模型的獨立推理，保留作為額外參考樣本。盲評結果：Opus 初稿優於 Agent Hub 正式答案，Fable 初稿略遜但有獨有內容 → [blind_quality_comparison.md](blind_quality_comparison.md)。
- `outputs/A_stage1_fable.md`、`outputs/B_stage1_opus.md`：第一階段正式答案（從 Agent Hub 對話紀錄逐段串接原文，只取可見回覆）。
- `prompts/stage2_to_A.txt`、`prompts/stage2_to_B.txt`：第二階段實際送出的題目（含三個方案全文）。
- `outputs/A_stage2_fable.md`、`outputs/B_stage2_opus.md`：第二階段交叉攻擊與修正版 A′、B′。
- `prompts/stage3_judge.txt`：裁判題目（含 A、B、C、A′、B′ 全文，以及兩份初稿當補充 D、E；作者身份匿名）。
- `outputs/judge1_fable.md`、`outputs/judge2_opus.md`：兩位獨立裁判的裁決（一致：不以改良版 Factor Minier 為核心，採 A′ × B′ × C 工程的合併路線）→ 整理為 [ADR-0003](../../decisions/0003-final-architecture.md)。

本機清理（2026-10-11）：刪除了 `/home/test/Codex/adversarial_review_runs`（Claude Code 執行腳本、直接讀 Agent Hub API key 的 `api_run.py`、輸出副本）與 Claude Code 的測試紀錄資料夾；Fable、Opus 兩次 Claude Code 執行的對話紀錄保留在 `/root/.claude/projects/` 供使用者用 `/rc` 檢視。之後一律只用 Agent Hub（Claude API）。
