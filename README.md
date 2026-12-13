# logical_skill_agent

論理的思考のフィードバックを受けるためのスキルとエージェント。Claude Code・Codex・Kiro で使える。

報告・相談の下書きや検討メモを渡すと、MECE／論理的思考／クリティカルシンキングの観点で、上長役として構造面のレビューを返す。FBは返す前に検査役のエージェントが論理的整合性を検査する。点数をグラフつきで記録に残すので、指定した期間の伸びている点と継続的な課題を後から分析できる。文章を直してもらうためではなく、構造的に考えるクセを身につけるために使う。

## 構成

```
.agents/skills/logic-feedback/     # スキル本体（ここだけを編集する）
├── SKILL.md                       # 役割・手順・出力形式
└── references/
    ├── definitions.md             # 判定基準となる定義集
    ├── scoring.md                 # 採点基準
    ├── log-format.md              # FB記録の形式・指摘タグ一覧
    └── cross-check.md             # 相互検査の流れと検査項目
└── scripts/
    └── fblog.py                   # 記録の検査・点数グラフ・期間の集計

.claude/skills/logic-feedback      # → .agents/skills/logic-feedback へのシンボリックリンク
.kiro/skills/logic-feedback        # → 同上

.claude/agents/logic-reviewer.md   # Claude Code 用エージェント（レビュー役）
.claude/agents/logic-checker.md    # Claude Code 用エージェント（検査役）
.codex/agents/logic-reviewer.toml  # Codex 用エージェント（レビュー役）
.codex/agents/logic-checker.toml   # Codex 用エージェント（検査役）
.kiro/agents/logic-reviewer.json   # Kiro 用エージェント（レビュー役）
.kiro/agents/logic-checker.json    # Kiro 用エージェント（検査役）

AGENTS.md                          # Codex・Kiro 向けの案内（CLAUDE.md からも読み込む）
feedback-log/                      # FBの記録（git 管理しない）
feedback-log/trends/               # 傾向分析のレポート
```

スキル本体は1か所にだけ置き、各ツールはそこを参照する。各ツールのエージェント定義は「スキルを読んで従う」だけの薄いラッパーなので、定義や採点基準を変えるときは `.agents/skills/logic-feedback/` だけを直せばよい。

## 使い方

このディレクトリを各ツールで開いて使う。

### Claude Code

```
/logic-feedback
（レビューしてほしい文章を貼る）
```

または「logic-reviewer でこの報告文を見て」。

相互検査（検査役 `logic-checker` による FB の検査）は、メインの会話で `/logic-feedback` を使ったときに行われる。Claude Code のサブエージェントはさらにサブエージェントを起動できないため、`logic-reviewer` 経由では同じ検査項目による自己検査になる。

### Codex

`.agents/skills/` のスキルが自動で読み込まれる。「この報告文に論理的にFBして」と頼むか、エージェントとして「`logic_reviewer` にこの報告文をレビューさせて」と頼む。

### Kiro

`.kiro/skills/` のスキルが自動で読み込まれる。「この報告文に論理的にFBして」と頼むか、カスタムエージェント `logic-reviewer` を選んで使う。

### 傾向を分析する

「11月の傾向を分析して」「10/1〜10/31 を振り返って」のように期間を指定して頼むと、その期間の記録を読み、伸びている点・継続的な課題・次のアクションが効いたかをまとめたレポートを `feedback-log/trends/` に保存する。期間を指定しなければ直近30日。レポートは GitHub Discussion にそのまま貼れる。

数値の集計だけなら、スクリプトを直接実行してもよい。

```bash
python3 .agents/skills/logic-feedback/scripts/fblog.py trend --from 2026-11-01 --to 2026-11-30
```

## FBの流れ

```mermaid
flowchart LR
  A[入力] --> B[レビュー役: FB案]
  B --> C[検査役: 独立読解と15項目の検査]
  C -->|NG| D[レビュー役: 採用か反論か]
  D -->|反論| C
  D --> E[記録・グラフ]
  C -->|NGなし| E
```

検査役は FB案を読む前に入力だけから自分で採点し、FB案の点数と2点以上ずれた軸を論じる。ほかに、引用が原文にあるか、点数がアンカーと合うか、指摘から次のアクションまでの筋が通っているかなどを確かめる（`cross-check.md`）。往復は最大2回で、合意できなかった点は両論をFBに書く。

## 次のアクション

FBの最後に、指摘の共通原因から導いた一段抽象度の高い**原則**を一つ示し、それを「今回の文章で」「次の似た場面で」の行動と「できたかの確かめ方」に具体化する。

| 段階 | 例 |
|---|---|
| 具体すぎ | 冒頭に「A案を推奨します」と書く |
| ちょうどよい（原則） | 書き始める前に、結論を一文で言えるか確かめる |
| 抽象すぎ | 結論ファーストを意識する |

原則で減らしたい指摘タグを記録に残すので、傾向分析で原則が効いたかを確かめられる。

## グラフ

GitHub（Discussion・Issue）でそのまま表示できる形で出す。

- 各回の点数: 軸ごとのテキストバー（`████████░░`）
- 推移: Mermaid の `xychart-beta`（総合点の棒＋折れ線、指摘タグの回数の棒）と表

## 見てもらえるもの

| 種類 | 例 | 主に見る点 |
|---|---|---|
| 伝える文章 | 報告、相談、説明、チャット文 | 結論が先にあるか、根拠とつながっているか |
| 分解・整理 | 課題の洗い出し、選択肢の列挙 | MECE |
| 主張・判断 | 提案、結論、原因分析 | 推論の型と妥当性、検証 |
| 進め方の相談 | 「検討してください」と言われたが何をすればいいかわからない | 問いの分解 |

## 点数

入力に関係する軸だけを1〜5で採点し、平均×20で100点満点の総合点を出す。各軸の点数の基準（アンカー）は `scoring.md` にある。

| 軸 | 何を見るか |
|---|---|
| 構造 | 結論が先にあり、根拠とのつながりが見えるか |
| MECE | 観点が一つで、具体レベルが揃い、抜け漏れダブりがないか |
| 推論 | 根拠から結論へ第三者がたどれるか |
| 検証 | 根拠を確かめているか、事実と解釈を区別しているか |
| 分解 | 「検討」をゴール→問い→必要な情報→成果物に具体化できているか |

## 記録

FBのたびに `feedback-log/YYYY-MM-DD-HHMM-<題材>.md` が1つできる。先頭のYAMLフロントマターに点数・指摘タグ・次のアクションの原則・相互検査の結果が入り、本文に入力とFBと検査の経過が残る。形式は `log-format.md` を参照。保存のたびに `fblog.py check` で形式と総合点の計算を確かめる。

業務の文章が入るので `.gitignore` で git 管理から外している。記録もリポジトリに残したい場合は `.gitignore` の該当行を消す。

## FBの方針

- 判定基準は `definitions.md` の定義。一般論ではなく自分で決めた定義に照らす
- 指摘は優先度順に最大3つ。該当箇所を必ず引用する
- FBは返す前に相互検査を通す
- 書き直した完成版は最初から出さず、自分で直すための問いを返す。「直した例を見せて」と言えば例を出す
- 内容の正誤ではなく構造（結論・根拠・つながり・分け方）を見る

## 他のプロジェクトから使う

| ツール | コピー先 |
|---|---|
| Claude Code | `~/.claude/skills/logic-feedback`、`~/.claude/agents/logic-reviewer.md`、`~/.claude/agents/logic-checker.md` |
| Codex | `~/.agents/skills/logic-feedback`、`~/.codex/agents/logic-reviewer.toml`、`~/.codex/agents/logic-checker.toml` |
| Kiro | `~/.kiro/skills/logic-feedback`、`~/.kiro/agents/logic-reviewer.json`、`~/.kiro/agents/logic-checker.json` |

スキルはシンボリックリンクにしておくと、このリポジトリの変更がそのまま反映される。

```bash
ln -s "$PWD/.agents/skills/logic-feedback" ~/.claude/skills/logic-feedback
```

記録は作業中のプロジェクトの `feedback-log/` にできる。1か所にまとめたい場合は、そのプロジェクトの AGENTS.md や CLAUDE.md に保存先を書いておく。

## Windows で使う場合

`.claude/skills` と `.kiro/skills` はシンボリックリンクなので、clone 前に `git config --global core.symlinks true` を設定し、開発者モードを有効にしておく。
