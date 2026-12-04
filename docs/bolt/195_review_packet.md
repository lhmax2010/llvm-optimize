# 195 · 批次 2 评审材料

基线 `d690b3a182db27ea100b574c5b31c352ffc90aef`，候选 `6b06e0a95b49faecbe305481784e7f077a0e116b`，本地 `final-prep` `57e376feb51430564c7ecc57dfdcb14428dcaba5`。测试提交 `1104ad0c55304fca2e8c927996af5031ee23d126` 已从本地发布系列移除。READY 提交为 `3cf736384fb9b0fe8c63103f7ddf9500f674ccd8`，使用前需完成 QB 与基准测试。

增加按 T/D 和开关选择的 PGO/BOLT 资产、缺项目映射的回退、资产校验、Ninja PGO 与运行时门禁和归档转换重试。

[完整内容 diff，二进制列出 blob ID](../../tools/bolt/results/task195/release.diff) · [diffstat](../../tools/bolt/results/task195/release.diffstat) · [提交说明草稿](../../tools/bolt/results/task195/commit-message-draft.txt) · [Gerrit 评论草稿](../../tools/bolt/results/task195/gerrit-comment-draft.txt)

把以下英文提示分别发给 Claude Code、Codex reviewer 和 Kimi Code。在提示末尾附本页的基线、`final-prep` 提交号及完整 diff。把结果保存到 `W/temp/review-session/claude-code-review-195.md`、`W/temp/review-session/codex-review-195.md` 和 `W/temp/review-session/kimi-code-review-195.md`。

> Review Batch 2 against the exact release baseline. Audit the complete diff and the profile manifest. Check that T and D select only their own assets, corrupt or duplicate mappings fail, a missing project falls back safely, and the default PGO switch stays off. Check the compressed and expanded asset identities, Ninja profile-use coverage, post-strip ELF load equivalence and BOLT stale limits. Report findings by severity with file and line, starting with correctness regressions. Distinguish observed results from assumptions and identify missing tests. Keep changes and publication out of scope.

包含压缩 Source 的完整二进制 diff 保存在 `W/archive/task195/final-prep.full.diff`。也可从本地 `final-prep` checkout 运行 `git diff --binary --full-index <基线> <final-prep>` 取得。 [大小和 SHA256](../../tools/bolt/results/task195/release-full-diff.json)

发布系列明确验证了显式启用 PGO 时拒绝 UNQUALIFIED。缺项目映射的回退用临时 READY 夹具验证，正式 manifest 未改。 [生产状态拒绝](../../tools/bolt/results/task195/final-prep-static/unqualified-rejection.json) · [回退夹具](../../tools/bolt/results/task195/final-prep-static/fallback.json)
