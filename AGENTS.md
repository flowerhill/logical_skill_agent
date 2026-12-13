# AGENTS.md

このリポジトリは、論理的思考のフィードバックを受けるためのスキルとエージェントの置き場。Codex・Kiro・Claude Code で共通して使う。

## 文章・考えのレビューを頼まれたら

報告・相談・提案の下書き、課題の分解、「検討してください」と言われた件の進め方などを見せられたら、`.agents/skills/logic-feedback/SKILL.md` を読み、その手順に従ってFBする。FB案は検査役のエージェント（`logic-checker`）に検査させてから返し、点数をグラフつきで `feedback-log/` に記録する。期間を指定して傾向の分析を頼まれたら、同じ SKILL.md の「傾向分析」に従う。

## ファイルの配置

- スキル本体は `.agents/skills/logic-feedback/` だけにある。`.claude/skills/` と `.kiro/skills/` はそこへのシンボリックリンク
- 定義・採点基準・記録形式を変えるときは `.agents/skills/logic-feedback/` 以下を編集する
- エージェントはレビュー役（`logic-reviewer`）と検査役（`logic-checker`）の2つ。定義は各ツール用に薄いラッパーとして置いている（`.claude/agents/`、`.codex/agents/`、`.kiro/agents/`）。中身はスキルを読ませるだけにして、内容を重複させない
- `feedback-log/` は個人の記録なので git 管理しない
