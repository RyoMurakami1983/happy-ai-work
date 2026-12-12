# Work Artifacts

`interview-with-docs`、`to-prd`、`domain-modeling`、`technical-design`、`implement`の間で渡す成果物の既定構造です。

## Canonical doc structure

```text
docs/
  grill_results/
    001_GRILL_WITH_DOCS_RESULT.md
  prd/
    001_PRD.md
  domain/
    001_DOMAIN_MODEL.md
  design/
    001_TECHNICAL_DESIGN.md
  plan/
    001_PLAN.md
  adr/
    0001-short-slug.md
```

## Numbering rules

- `grill_results` / `prd` / `domain` / `design` / `plan` は同じ案件番号 `NNN` を共有する
- ADR は `docs/adr/0001-short-slug.md` の独立連番を使う

## 保存ポリシー（saved-by-default）

成果物は保存を既定とし、handoff の `artifacts` には実在する確定pathを列挙します。

- 用語集の作成・更新は[用語と意味の境界の保存](../../domain-modeling/references/CONTEXT-FORMAT.md)に従う
- `to-prd` は `docs/prd/NNN_PRD.md` を保存する
- `domain-modeling` のモデル化は既存のドメイン文書、なければ `docs/domain/NNN_DOMAIN_MODEL.md` へ保存する。用語整理だけなら用語集の更新で終え、モデル文書は作らない
- `technical-design` はMarkdownのみなら `docs/design/NNN_TECHNICAL_DESIGN.md`、新規のHTML併用案件なら `docs/design/NNN_design/NNN_TECHNICAL_DESIGN.md` を正本として保存する。形式は同skillの出力契約に従う
- `implement`の計画段階は `docs/plan/NNN_PLAN.md` を保存する
- `interview-with-docs` は、結果を後続PRDへ根拠・未決事項・重要判断として引き継ぐ場合を除き、`docs/grill_results/NNN_GRILL_WITH_DOCS_RESULT.md` を保存する

### 図入りHTMLを併用する場合

目的・要件・ACの対応、設計の構成・処理順・状態、複数sliceの依存・開始条件を人が判断するときは、Markdown正本への入口としてオフラインHTMLを追加できる。小変更へ図やHTMLを要求しない。利用者の形式指定と既存repo規約を優先する。

- PRDの正本は `docs/prd/NNN_PRD.md` を保ち、`NNN_presentation.json` と `NNN_prd/NNN_PRD.html` 等を追加する
- 新規の設計資料は `docs/design/NNN_design/` に正本、`NNN_DESIGN.html`、表示用入力、必要な図と確認記録をまとめられる
- 計画の正本は `docs/plan/NNN_PLAN.md` を保ち、`NNN_presentation.json` と `NNN_plan/NNN_PLAN.html` 等を追加する
- 既存資料を自動移動しない。handoffは既定pathを推測せず、正本と派生資料の実在pathを渡す
- HTMLは要約・図・詳細の表示であり、独立した規範入力や実装開始の許可にはしない。正本更新・PLAN_DONEへの改名後は表示用入力とリンクも揃え、再生成する

形式ごとの保存・同期は[PRD HTML](../../to-prd/references/html-prd.md)、[設計HTML](../../technical-design/references/html-design.md)、[計画HTML](html-plan.md)を参照する。

### conversation-only exceptions

次の保存必須条件に該当せず、利用者が文書不要と明示した場合はその指定を尊重します。指定がなくても、小さく低リスクの変更（small one-slice または独立した少数のslice）で後続handoffや判断記録が不要なら、会話内で完結できます。引き継ぎで保存の省略を伝えるときは `artifacts: conversation-only` と具体的な `exception reason:` を併記します。

multi-repo、public contractの変更、long-lived structure、compatibility、migration / operationsへの影響がある案件では例外を選べません。

複数sliceという理由だけで例外を禁止しないが、実依存・外部開始条件・HITL・再開時の判断記録が必要なら保存する。利用者の文書不要指定と保存必須条件が競合するときは、その競合だけ確認する。

small one-sliceや工程省略を判断するときは[垂直スライスと短縮条件](vertical-slice.md)を参照します。単一sliceでも設計・計画が必要な場合があります。保存を省略できることと実装開始の許可は別に確認します。

## Write timing

- grill結果を後続PRDへ引き継がない場合は grill 完了時に保存する
- PRD / design は各skillの完了時、planは実装に入る前（plan-onlyなら計画完了時）にcanonical pathへ保存する
- 全sliceがPASSし、今回保存した計画がある場合だけ、既存の完了記録を上書きせず `docs/plan/NNN_PLAN_DONE.md` へ改名する。会話で完結した場合は作成不要

## 計画と実装の接続

`docs/plan/NNN_PLAN.md` は人間向けの進捗計画です。
`implement` は各 slice の直前に slice contract を再固定し、TDD loop と slice gate を実行します。
次の工程・担当者へ渡すhandoffには `artifacts:` フィールドを含めます。通常は保存したpathを列挙し、例外時は `artifacts: conversation-only` と `exception reason:` を併記します。`implement` は bootstrap でpathの存在と例外条件を確認します。会話内計画で進めた明確な低risk変更が引き継ぎなしで完了する場合は、利用者への完了報告にこれらのフィールドは不要です。

multirepository fleet の contract verification が読む repo root の `plan.md` YAML front-matter とは別物として扱います。

## 引き継ぎの書き方

指定の形式・保存先を使い、完了・検証、成果物、残件・再開点の順に書く。

- 実行したコマンドは結果と対にし、未実行のコマンドは再開側に置く。
- 上記の `artifacts:` に、改名前の名前を残さず保存後の計画パスを記す。
- `finalized_contract` は主要な恒久targetと採用した規範の対応、除外した責務が混ざっていないことを記す。interactive UIは `code complete`・`runtime verified`・`user validated` と残る本人確認を示す。

## PLAN template

PLANの正本テンプレートは`../assets/NNN_PLAN_TEMPLATE.md`に置きます。
PLAN は進捗を追う補助であり、重い工程表ではありません。

含めるもの:

- `GOAL`
- `Success Criteria`
- `Out of Scope`
- `Design Artifacts`と実装で守る既決の構造判断
- `Behavior List`
- `Vertical Slices`
- 各 slice の `HITL / AFK`
- 各 slice の `Test surface`
- 新機能・不具合修正は `First test`、`RED command`、`RED expectation`、`GREEN command`
- 振る舞いを保つ整理やREDの成立しない文書・設定は、代替検証の方法と期待結果
- `Acceptance command`
- `Return Conditions`

含めないもの:

- 毎回の MVP 技術選定
- 詳細すぎるモジュールテスト仕様
- 実装後の PR / review / furikaeri 手順
- phase ごとの自動停止指示
