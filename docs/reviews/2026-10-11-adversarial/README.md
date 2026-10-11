# 2026-10-11 跨模型對抗審查

目的：找出 FM v3 提案（方案 C，[設計](../../design/FACTOR_MINIER_V3_DESIGN.md)）的盲點，並找有沒有成功率更高的路線。結論會寫進 [ADR-0003](../../decisions/0003-final-architecture.md)。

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
| 研究者 A | Claude Fable 5.1，effort max | `s_7357d7b64167`（側欄「對抗者 A（Fable 5.1 max）」） |
| 研究者 B | Claude Opus 5.5，effort max | `s_ae178d44f376`（側欄「對抗者 B（Opus 5.5 max）」） |
| 方案 C 作者 | Claude Opus 5.5，effort xhigh（主 session） | 本 repo 綁定的對話 |

## 檔案
- `prompts/`：第一階段盲測題目、第二階段反方題目。
- `outputs/prelim_*_claude-code_no-web.md`：**初稿**。第一次嘗試是在本機用 Claude Code 命令列跑的（不符合 Agent Hub 規則：使用者看不到、計費到另一個帳號，而且網路工具被權限擋掉）。內容是兩個模型的獨立推理，保留作為額外參考樣本，但不是正式結果。
- 正式結果完成後會放在 `outputs/`：`A_stage1.md`、`B_stage1.md`、`A_stage2.md`、`B_stage2.md`、`judge.md`。
