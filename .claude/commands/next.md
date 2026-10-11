依 CLAUDE.md 與 docs/COLLABORATION.md 領下一個任務：

1. 讀 `CLAUDE.md`、`docs/STATUS.md`、`docs/SPEC.md`、`docs/tasks/README.md`。
2. `git fetch origin && gh pr list --state open`：列出已被認領（標題 `[T-xxx]`）的任務。
3. 挑一個「待辦」、前置任務都已合併、沒有 open PR 的任務；說明選它的理由與驗收條件。
4. 沒有可領的任務時說明原因並停下來，不要自己發明任務。
5. 認領：從基準分支開 `feat/T-xxx-<簡短英文>`，任務檔狀態改「進行中」並填分支，commit、push，開 draft PR（標題 `[T-xxx] ...`）。之後只改任務檔列出的 owned paths。

$ARGUMENTS
