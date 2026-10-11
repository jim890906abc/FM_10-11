# 多 session 協作流程

> 多個 Claude Code（本機／雲端）、Codex、Agent Hub 對話會同時在這個 repo 工作。這份文件規定怎麼領任務、怎麼分工不打架、怎麼合併。

## 1. 分支
- **基準分支**：`claude/20261011-805d`（目前也是 GitHub 預設分支）。使用者若建立 `main` 並改成預設，STATUS 會更新，之後以 `main` 為準。
- **任務分支**：`feat/T-xxx-<簡短英文>`，從最新的基準分支開出。一個任務＝一個分支＝一個 PR。
- **Agent Hub 對話**的分支由 Agent Hub 綁定、不能自己開新分支：適合做規劃、審查、文件，或在自己被綁定的分支上完成一個任務再開 PR。
- 不 force-push、不改寫已推送的歷史。需要基準分支的新內容時：`git fetch origin && git merge origin/<基準分支>`。

## 2. 領任務（認領＝開 draft PR）
1. `git fetch origin && gh pr list --state open`：看哪些任務已被認領（PR 標題以 `[T-xxx]` 開頭）。
2. 讀 [docs/tasks/README.md](tasks/README.md)，挑一個「待辦」、前置任務都已合併、而且沒有 open PR 的任務。
3. 立刻開分支，在任務檔把狀態改成「進行中」並填上分支名，commit、push，然後開 **draft PR**：
   ```bash
   git checkout -b feat/T-101-calendar origin/claude/20261011-805d
   # 編輯 docs/tasks/T-101.md 的狀態欄
   git commit -am "Claim T-101" && git push -u origin feat/T-101-calendar
   gh pr create --draft --base claude/20261011-805d --title "[T-101] CME session calendar" --body "Implements docs/tasks/T-101.md"
   ```
4. 兩個 session 撞到同一個任務：PR 較早建立的那個保留，另一個關掉自己的 PR、改領別的任務。

## 3. 只改自己的檔案
- 每個任務檔列出 **owned paths**。只改這些路徑、對應的 `tests/<module>/`、以及自己的任務檔與交接檔。
- **共享檔案**（`src/fm3/schemas.py`、`src/fm3/config.py`、`config/*.yaml`、`docs/SPEC.md`、`CLAUDE.md`、`docs/COLLABORATION.md`、`pyproject.toml`、`.github/`）只能用獨立的 **`[contract]` PR** 修改：標題寫 `[contract] ...`，說明原因與影響的模組，請一個依賴它的任務 session 審查。
- 需要別的模組還沒做好的功能：照 SPEC 的契約寫一個**最小的 stub 或 fake 放在自己的測試裡**，不要去改別人的模組。
- `docs/STATUS.md` 只在 PR 合併時更新「已完成」與任務狀態，改動盡量小，避免衝突。

## 4. 完成與審查
1. 本機先跑 `ruff check .`、`pytest`；CI 必須綠燈。
2. 寫交接：`docs/handoffs/<日期>-T-xxx.md`（模板見 [handoffs/TEMPLATE.md](handoffs/TEMPLATE.md)）；任務檔狀態改成「待審查」。
3. 把 draft PR 轉成 Ready，PR 描述寫：做了什麼、怎麼驗證、驗收條件逐項打勾、已知限制。
4. **審查**：由另一個 session 做（優先不同廠牌模型）。審查者照下列清單留言，最後一行寫 `Review: approve` 或 `Review: changes requested`：
   - 符合 SPEC 契約與 ADR-0003 門檻？有沒有前視（截斷測試）？時間與時區語義正確？
   - 只改了 owned paths？測試涵蓋驗收條件？沒有數據、機密、大檔？
   - 所有帳本、亂數、決定性要求都做到？
5. 審查通過且 CI 綠燈後，由作者或使用者用 **Squash and merge** 合併到基準分支，並在 STATUS「已完成」加一行。
   （所有 session 都用同一個 GitHub 帳號，GitHub 不允許自己 approve 自己的 PR，所以審查用留言表達。）

## 5. 溝通
- 任務相關的問題寫在該 PR 的留言；跨任務的問題開 GitHub issue，標題以 `[T-xxx]` 或 `[contract]` 開頭。
- 需要使用者決定的事：寫進 `docs/STATUS.md`「待決事項」，並在 PR 或 issue 說明，然後停下來等。
- 發現別人模組的 bug：開 issue 並附最小重現，不要直接改。

## 6. 環境注意
| 環境 | 注意 |
|---|---|
| Claude Code 雲端 | 全新容器：`pip install -e ".[dev]"`；需要數據時才跑 `scripts/fetch_data.py`；不要把大檔留在 repo |
| Claude Code 本機（使用者的 VM） | 約 9 GB RAM、swap 常滿；用 repo 的 `.venv`；讀大 CSV／Parquet 要分塊 |
| Agent Hub | 分支被綁定；適合主持審查、整合、文件 |
| Codex | 讀 AGENTS.md → CLAUDE.md；建議擔任「實作 B」與跨廠牌審查 |

## 7. 硬規則（摘自 CLAUDE.md）
機密不進 repo；數據不進 git；**任何 session 都不得讀 `data/vault/`**；每次策略評估都寫帳本；百分比與距離特徵用原始價；未經登記的規格不得正式評估；不 force-push。
