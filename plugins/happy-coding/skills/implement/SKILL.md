---
name: implement
description: >
  合意済みの要求・設計・issueから実装順とvertical slicesを計画し、許可された範囲をTDDと検証で完了する。
  実装計画だけの依頼にも使い、その場合は計画で停止する。PR作成は明示依頼時のみ。
---

# implement

合意済み要求・設計・Issueから垂直スライスを計画し、許可された実装をTDDと受け入れ検証で閉じる。要求不足は `interview-with-docs` / `to-prd`、新たな構造判断は `technical-design` へ戻す。PR作成まで明示されていれば、検証後に対象repoの手順と利用可能なGitHub操作で作成し、対象ブランチ・差分・URLを確認する。マージには別途許可が必要。PR review対応・pre-PR review・furikaeriは別工程。

## 許可と保留

- **計画のみ**。実装許可を要さず調査・計画で止め、計画・未確定事項・許可状態・次の判断を返す。実装コード・test・設定の変更／実行や `PLAN_DONE` への改名はしない。
- **実装**。着手直前に利用者の明示依頼・承認を最新制約と照合する。handoffの自己申告、Issue選択、PRD・計画への賛意、設計review PASSは着手許可に含めない。明示済みの範囲は計画承認を挟まず、[短縮条件](references/vertical-slice.md)を満たす工程も再確認せず省略できる。
- **継続**。目的・AC・公開契約・採用構造・許可範囲・実依存・HITL・回復可能性を保てる順序変更や分割・統合は、理由と影響検証を計画に反映して進める。
- **保留**。仕様を推測で埋めず、契約変更、仕様の根拠不明、追加権限は `REPLAN_REQUIRED` とする。外部前提待ちも影響するsliceだけを保留し、確認先と再開条件を残して独立した許可済み作業を続ける。外部連絡は許可がある場合に行う。本人確認（HITL）は、利用者が依頼または合意済みACで完了条件に明示した場合だけ根拠を照合し、該当sliceを `HITL pending` とする。

## 計画と準備

目的・対象・対象外・ACと外部から観測できる振る舞い、許可を示す利用者発言、省略工程と理由、test／build／launchコマンドと戻り先を整理する。`finalized_contract` / `artifacts:` があれば採用した規範・exclusions・unknowns・主要targetとの対応と、保存先または理由付きの会話内例外を引き継ぐ。

新規UI・操作／遷移変更では[ui-design](../ui-design/SKILL.md)と関連原則・チェックリストを参照し、UX原則・操作設計は同skill、構造は `technical-design` に委ね、採用された操作設計を実装・検証へ移す。十分な設計は再利用し、参照だけの再設計・承認待ち・文書を増やさない。軽微な文言修正は影響点だけ確認し、非UI変更では起動しない。

[垂直スライスと短縮条件](references/vertical-slice.md)で実依存・順序・検証・戻り条件を決め、互換性・移行・運用・複数repoや後続判断が関わる場合は[計画の詳細](references/planning.md)を読む。[成果物規約](references/WORK_ARTIFACTS.md)に従い、既定で `docs/plan/NNN_PLAN.md` へ保存する（saved-by-default）。既存plan・契約・HITLは今回の許可と現状に照合し、旧planも再作成・移動せず使う。例外に合う小さな低risk変更（独立した少数のsliceを含む）が会話内で完結する場合は、変更と検証結果を短く返す。図入りHTMLを併用するときは[HTML計画](references/html-plan.md)を読む。

検証コマンド選定前に[検証ガイド](references/verification-communication.md)を読み、範囲・所要時間・実行順・開始前通知・外部ツールの模擬方法を決める。repo instructions・local hooks・workflow・git状態・build／test／launchを確認する。interactive appは[bootstrap checklist](references/interactive-app-bootstrap-checklist.md)、比較用ハーネスが必要なら[比較条件](references/interactive-app-comparable-harness-contract.md)を参照する。複数repoで `plan.md` に `dependencies.contracts.requires` がある場合だけ [複数repoの照合](references/planning.md#複数repoの照合)に従い `checkpoints/contract_verify.py` で読み取り検査する。

`artifacts:` の実在パスを照合し、欠落や誤記を調べて根拠のある計画だけ修復する。引き継ぎが `conversation-only` なら例外条件と `exception reason:` を確認する。保存必須なら実装前に保存する。保存禁止と安全な引き継ぎが競合する場合は、その点だけ確認する。今のsliceに必要な準備不足を直し、未確認の契約に基づく実装や無関係な整備を避ける。

## Slice contractとTDD

最初はtracer bulletで必要な層を薄く縦断し、目的・ACに関わる価値とリスクを早く確認する順に進める。planの有無を問わず、各sliceの実装直前に対象振る舞い・非対象・public interfaceの確認点・検証方法・acceptanceコマンドを固定する。HITLがある場合は着手前に[本人確認の引き渡しと再開](references/planning.md#本人確認の引き渡しと再開)を読む。`finalized_contract` がある場合はslice・主要な恒久targetを採用根拠へ対応づけ、exclusion由来の責務、根拠不明、採用判断の変更は `REPLAN_REQUIRED` とする。

- **新しい振る舞い・不具合修正**は RED → GREEN → REFACTOR。最初のtest、REDの期待失敗理由、RED／GREENコマンドを先に決め、公開インターフェース経由でtestを一つ追加・更新し、対象理由での失敗を実測する。最小実装で通し、振る舞いを保って整理・再確認してから次testへ。層だけの分割、テストの一括先書き、先回り実装、private methodや内部呼び出し回数の固定を避ける。mockは外部API・時刻・乱数・file I/O・command等のsystem boundaryに限る。
- **振る舞いを保つ整理**は[安全なrefactoring](references/safe-refactoring.md)に従い、守る振る舞いを既存testや出力の前後比較で確認できれば、新たな失敗例は不要。文書・設定などREDが成立しない場合も、代わりの検証コマンドと期待結果を先に決める。

## 判定と引き継ぎ

各sliceでREDの失敗理由とGREENまたは代替検証、acceptance、公開インターフェース、過剰mock・不要な抽象化・先回り実装、契約との差を[判定チェックリスト](references/eval-checklist.md)の関連項目で確認する。選んだ方法の理由をACと実測証拠に照合する。

- `PASS` は必要な確認がすべて通った場合。契約が明確で不具合を確認したら `FAIL` とし、同じsliceで直す。
- `UNVERIFIED` は必要な証拠が足りない場合。利用できる代替手段を試し、なお未確認の条件・理由・再開方法を残す。推測で実装を直さず、独立した作業は続ける。
- `REPLAN_REQUIRED` は、要求／ACなら `to-prd` / `interview-with-docs`、構造／公開契約なら `technical-design`、権限なら利用者へ戻す。

変更が小さく範囲が明確で、既存テストで受入判定でき、チーム指定や独立レビューの必要もなければ単独で完了まで進む。GUI／interactive観測、trust boundary・移行・データ喪失・並行処理等の高リスク、広い回帰、弱い自己評価証拠、利用者指定では、可能なら独立レビューを行う。独立した確定sliceは変更対象・依存契約・統合責任を分けられる場合だけ並列化する。該当時に[独立レビューと並列実装](references/independent-review.md)を読む。

実行時の観測が必要な場合だけ[Web](references/runtime-evidence/playwright.md)、[Windows](references/runtime-evidence/flaui.md)、[Python GUI／pygame](references/runtime-evidence/python-gui.md)の該当手順を読む。操作／遷移は[ui-designの実行時確認](../ui-design/references/runtime-evidence.md)で設計の予測・採用操作・期待結果を代表操作と照合する。旧画面と変更後のC#ホストの互換性が要件なら[互換性検証](references/runtime-evidence/webview2-compatibility.md)を読む。可能な検証を進め、未観測の実機・物理入力・本人評価やACは明記し、未確認条件をPASSに含めない。

全slice PASSで[検証ガイド](references/verification-communication.md)に従って主な関心への対応と成果物の現在地を報告し、今回保存した計画がある場合だけ、既存の完了記録を上書きせず `docs/plan/NNN_PLAN_DONE.md` へ改名する。未完了分は次plan／handoffへ記し、全体を完了扱いにしない。再開者には[成果物規約](references/WORK_ARTIFACTS.md#引き継ぎの書き方)に従い、完了範囲・コマンドと結果、変更成果物・設計・計画の実在パス、残件と対象外、次に開くファイル・コマンド・戻り先と理由を渡す。`finalized_contract` は採用根拠との対応と除外範囲、interactive UIは実装済み・実行時確認済み・本人確認済みの各状態と残る本人確認を示す。

## 手戻りfeedback（Preview）

実際の手戻りや利用者の修正指示に、Happy AI Workの指示・境界・検証へ再利用できる候補があるときだけ、作業の完了報告（未完了ならblockerと再開点）の後に利用可能な `happy-improvement`の`happy-add-issue` の「手戻りfeedback（Preview）」へ渡す。単発の好み・誤字・通常のTDDは対象外で、原因をskillに自動帰属しない。同じ出来事は設計と実装をまたいでも一候補とし、提示済み・保留・辞退済みは再提示しない。この試用導線を完了条件や自動投稿にせず、候補なし・利用者辞退・`happy-add-issue`が未導入の場合は追加確認・導入待ちを増やさず元の作業を閉じる。
