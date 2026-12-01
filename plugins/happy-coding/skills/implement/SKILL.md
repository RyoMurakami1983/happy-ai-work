---
name: implement
description: >
  合意済みの要求・設計・issueから実装順とvertical slicesを計画し、許可された範囲をTDDと検証で完了する。
  実装計画だけの依頼にも使い、その場合は計画で停止する。PR作成やふりかえりは別skill。
---

# implement — TDDで実装して閉じる

要求・設計・issueから順序とvertical sliceを計画し、許可範囲を実装・検証してhandoffで閉じる。構造判断は`technical-design`、PR作成・PR review対応・pre-PR review・furikaeriは別skillが所有する。

## 1. 契約と許可

- **計画のみ**。実装許可は不要。調査・計画で閉じ、計画・未確定事項・許可状態・次の判断を返す。実装コード・test・設定の変更／実行や `PLAN_DONE` への改名はしない。
- **実装開始**。着手直前に会話の明示依頼・承認と最新制約を照合する。handoffの自己申告、Issue選択、PRD／計画への賛意、設計review PASSは許可の根拠にしない。実装が明示済みなら計画承認を挟まず検証まで進む。同じ範囲で[短縮条件](references/vertical-slice.md)を満たす工程の省略も再確認不要。
- **継続**。実行を妨げる前提や下記の保留条件がなければ、工程やsliceをまたいで進める。分割・統合・順序変更は、目的・AC・公開契約・採用構造・許可範囲・実依存・HITL・回復可能性を保てるなら、理由と影響検証を計画に反映して続ける。
- **保留**。仕様の穴は推測で埋めず、契約変更・根拠不明・追加権限は影響部分を `REPLAN_REQUIRED` とし、外部前提待ちも該当sliceだけを保留する。確認先と再開条件を計画へ残し、独立した許可済み作業を続ける。外部連絡には許可を確認する。人による確認（HITL）は、利用者が依頼または合意済みACで完了条件と明示した場合だけ、根拠を照合して該当sliceを `HITL pending` とする。

契約として次を整理し、必要十分な形へ圧縮する。要求不足は`interview-with-docs`／`to-prd`、新しい構造判断は`technical-design`へ戻し、不要な設計議論を広げない。

- 目的・対象・非対象・AC、主要なuser-visible behavior／外部観測contract
- 実装許可の根拠となる利用者発言、省略工程と理由
- `finalized_contract`があれば採用normative source・exclusions・unknowns・主要target trace
- `artifacts:`があれば保存pathか、例外理由付き`conversation-only`か
- test／build／launch commandと戻り先

新規UIまたは操作・遷移変更は[ui-design](../ui-design/SKILL.md)と関係するprinciples／checklistを参照する。UX原則・操作設計はui-design、構造はtechnical-designが所有し、採用操作を実装・検証へ落とす。十分な合意済みUI設計は再利用し、参照だけの再設計・承認待ち・文書を増やさない。非UI変更では起動せず、軽微な文言修正は影響観点だけ確認する。

## 2. 計画とbootstrap

[垂直スライスと短縮条件](references/vertical-slice.md)で振る舞い・AC・実依存・順序・検証・戻り条件を整理する。明確な低risk変更は短い会話内計画でもよい。後続判断・互換性・移行・運用・複数repoが関われば[計画の詳細](references/planning.md)を読む。

計画は既定で`docs/plan/NNN_PLAN.md`へ保存する（saved-by-default）。省略条件と引き継ぎ時の記録は[成果物規約](references/WORK_ARTIFACTS.md)に従う。既存plan・`finalized_contract`・HITL契約は今回の許可と現状に照合して再利用し、旧skillのplanを再作成／移動させない。

明確な低risk変更を会話内計画で進め、その場で完了する場合は、変更内容と検証結果を短く報告する。

検証コマンドを決める前に[検証ガイド](references/verification-communication.md)を読み、確認範囲、所要時間、実行順を決める。実行前の通知と外部ツールを模擬するテストも同ガイドに従う。

bootstrapでrepo instructions・local hooks・workflow・git状態・build／test／launchを確認する。interactive appは`references/interactive-app-bootstrap-checklist.md`、複数repoで`plan.md`に`dependencies.contracts.requires`がある場合だけ`checkpoints/contract_verify.py`でrequired artifactを検証する。

handoffの`artifacts:`列挙pathは実在を確認し、欠落／誤記を調べ、根拠が揃う計画はこの段階で修復する。未確認contractを推測して実装しない。`conversation-only`は`exception reason:`と例外条件を確認し、保存必須なら実装前に保存する。保存禁止と安全な引継ぎが両立しないときは競合だけ確認する。今のsliceを壊すbootstrap不足は直し、無関係な整備は混ぜない。

## 3. slice contract

planの有無を問わずslice contractを実装直前に固定する。

目的・ACに届くため何を先に確かめるかでsliceの順序を選び、短く終わる作業だけを優先しない。最初は必要な層を薄く縦断するtracer bulletを優先し、DBだけ・UIだけ・testだけのhorizontal sliceを避ける。各sliceで対象振る舞い・非対象・public interfaceの確認観点・最初の追加／更新test・RED commandと期待失敗理由・GREEN command・acceptance commandを短く固定する。

HITLの完了条件があるsliceは、着手前に[本人確認の引き渡しと再開](references/planning.md#本人確認の引き渡しと再開)を読む。`finalized_contract`付きではsliceと主要な恒久targetのnormative source対応を確認し、exclusion由来の責務・source不明・採用decision変更は補完せず`REPLAN_REQUIRED`とする。

## 4. RED → GREEN → REFACTOR

対象理由で失敗するtestを1つ書いてREDを実測し、通す最小実装でGREEN、振る舞いを保って読みやすさ・重複・境界を整える。次testも同じslice内で繰り返す。保守性改善が主なら[safe-refactoring.md](references/safe-refactoring.md)で守る振る舞いと比較手段を先に固定する。

1 test→1 minimal implementation、public interface経由の振る舞いを守る。private methodや内部collaborator回数を固定せず、mockは外部API・時刻・乱数・file I/O・command等system boundaryに限る。speculative codeとall tests firstのhorizontal slicingを避ける。docs-only／config-onlyなどREDが成立しなければTDDを装わずverification commandと期待結果を契約へ残す。

## 5. gateとHITL

各sliceでRED実測と失敗理由の一致・GREEN実測・acceptance成功・public interface確認・speculation／不要抽象化／過剰mockの不在・contract差分の`FAIL`／`REPLAN_REQUIRED`分類を証拠で評価する。詳細は[eval-checklist.md](references/eval-checklist.md)の関係項目だけを使う。 既存の計画・差分にある選択理由と、AC・実測証拠に照らした結果を対応させる。手順の消化を効果の証明にせず、未観測は未確認として残す。

- `PASS`: 次sliceへ
- `FAIL`: 同sliceの実装へ
- `REPLAN_REQUIRED`: 要求／ACは`to-prd`／`interview-with-docs`、構造／公開契約は`technical-design`、権限は利用者へ

チーム編成の指定も独立レビューの必要もなく、変更範囲が明確で既存テストで受入を判定できる小変更は、単独で実装・検証まで進める。

GUI／interactive観測、trust boundary・migration・data loss・concurrency等高risk、広い回帰、弱い自己評価evidence、利用者指定では、利用可能なら独立レビューを行う。独立した確定済みsliceの並列実装は、変更対象・依存契約・統合責任を分離できる場合に限る。いずれかに該当するときは[独立レビューと並列実装](references/independent-review.md)を読む。

interactive evidenceが必要な場合だけ、webは[playwright.md](references/runtime-evidence/playwright.md)、Windowsは[flaui.md](references/runtime-evidence/flaui.md)、Python GUI／pygameは[python-gui.md](references/runtime-evidence/python-gui.md)を読む。操作／遷移変更は[ui-designのruntime確認](../ui-design/references/runtime-evidence.md)で合意設計の予測・採用操作・期待結果を代表操作と照合し、物理入力／本人評価の未確認はacceptance／HITL契約に従う。

旧画面と変更後のC#ホストの互換性が要件に含まれる場合は、[画面とC#ホストの互換性検証](references/runtime-evidence/webview2-compatibility.md)を読む。

実行可能な検証を進める。本人評価や実機確認が未実施ならその範囲を明記する。合意済みの受け入れ条件を検証できなかった場合は未確認と報告し、該当条件をPASSにしない。

## 6. completion handoff

全slice PASSで実装を閉じる。利用者報告は[検証の通知と報告](references/verification-communication.md)に従い、主要関心への対応と成果物の現在地を先に示し、証拠一覧をそのまま転記しない。

次の工程・担当者が再開するなら、[成果物規約](references/WORK_ARTIFACTS.md#引き継ぎの書き方)に従い、完了範囲、実行コマンドと結果、変更成果物と参照した設計・計画の実在パス、残件・対象外、次に開くファイル・実行するコマンド・戻り先と理由を渡す。`finalized_contract` 付きは実装と採用根拠の対応・除外範囲の確認、interactive UIは実装・実行時検証・本人確認の状態と本人確認の残件も渡す。

今回の`docs/plan/NNN_PLAN.md`は完了時だけ`docs/plan/NNN_PLAN_DONE.md`へ改名する。未完了は次plan／handoffへ切り出す。

PR／review／furikaeriは別skillへ渡す。

## 手戻りfeedback（Preview）

実際の手戻りや利用者の修正指示から、Happy AI Workの指示・境界・検証へ再利用できそうな改善が見えたときだけ、元の作業の完了報告（未完了ならblockerと再開点）を先に渡し、利用可能な`happy-improvement`の`happy-add-issue`にある「手戻りfeedback（Preview）」へ候補を渡す。単発の好み・誤字・通常のTDDだけでは起動せず、原因をskillへ自動帰属しない。同じ出来事は設計・実装をまたいでも一候補にまとめ、既に提示・保留・辞退された候補を再提示しない。

これは実利用で効果を確認する試用導線であり、自動投稿や作業の完了条件ではない。候補がない、利用者が試用を望まない、または`happy-add-issue`が未導入なら、このための追加確認・導入待ちを増やさず元の作業を閉じる。

## 必要時のリソース

- [planning.md](references/planning.md): 依存・移行・HITL・保存計画
- [html-plan.md](references/html-plan.md): 任意の図入り計画HTML
- `references/interactive-app-bootstrap-checklist.md`: bootstrap前提
- `references/interactive-app-comparable-harness-contract.md`: 比較前提
- `references/safe-refactoring.md`: 振る舞いを保つ改善単位
- `references/eval-checklist.md`: gate詳細
- `references/runtime-evidence/`: interactive evidence template
- `checkpoints/contract_verify.py`: 複数repo contract検証
