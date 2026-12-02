---
name: debug-and-fix
description: 特定の不具合、回帰、flaky failure、性能劣化について、症状を検出できる再現loopを作り、根本原因を証拠で絞り、最小修正と回帰確認まで完了する。原因説明だけでなく、直してgreenにする依頼で使う。
---

# Debug and Fix

開始時に症状と期待動作、環境・入力・version・発生頻度、成功条件、修正の依頼範囲、既知の正常状態か比較対象を固定する。flaky／hang／性能劣化では試行数か時間budgetと、修正前後の判定基準も決める。診断依頼では修正せず、GitHub Actionsだけの失敗は利用可能なら `ci-debug` を先に使う。

## 症状を検出できる再現ループ

関連コード、既存test、設定、履歴、redact済みlog、公式docsの読み取りと再現を短く往復し、観測事実と仮説を分ける。計画の有無にかかわらず、再現・検証commandの実行前に[検証の通知と報告](../implement/references/verification-communication.md)を読み、必要な通知と終了報告を行う。

通常の入口から、別のエラーと区別して元症状を検出し、修正後も同じ条件でred／greenを判定できるcommandを選ぶか作る。failing test、HTTP／CLI／fixture／snapshot、headless browserやtrace replay、最小harness、property／fuzz loop、bisection、旧版比較の順を目安に、無人で反復でき、なるべく高速で決定的な方法を使う。各試行にwall-clock timeoutを設け、timeout時はkill前に必要最小限のstack、dump、traceなどを採取し、子process treeまで回収する。pass・通常failure・timeout／hangを別々に記録する。

flakyではseed・time・filesystem・networkを固定するか、同じ刺激の反復、stress、隔離した並列実行で再現率を測る。baselineに試行数、failure／hang数、timeout、seed、elapsedを残し、修正前後を同じ試行数か時間budgetで比較する。単発成功でgreenとしない。性能ではlog追加前にbenchmark、profiler、query planなどでbaselineを取る。

red未確認なら調査中とし、推測だけの修正へ進まない。残りbudgetと権限の範囲で読み取り調査と実験を進める。budget切れや情報・権限の不足で止まる場合は、事実、未検証の仮説、試行結果、次の識別probeを示し、再現環境、redact済みartifact、追加budgetやinstrumentation許可など必要なものだけを求める。

## 原因を絞る

- 入力、設定、呼び出し元、data、stepを一つずつ減らし、残ったどの要素を外してもgreenになるところまで縮める。flakyでは同じsampling ruleで削減前後を比べ、単発成功で要素を除外しない。
- 独立した未知が複数あり、分担の手間を上回る証拠を得られる場合は[並列調査の手順](references/parallel-investigation.md)に従う。red未確認時は読み取りだけを分担し、担当はソースと共有作業ツリーを変更しない。親担当が共通環境と証拠を管理し、各実行は隔離するか親が直列で行う。
- 証拠が支える範囲で最大3〜5個の仮説を順位付けし、各仮説に原因なら観測される結果を付ける。上位から単一変数のprobeで区別し、否定根拠も記録する。
- 診断用instrumentationは最小量とし、logでtimingやraceが変わり得ることを考慮する。一時logには除去時に検索できる一意のtagを付ける。secret、個人data、認証headerはlog・artifactに残さず、本番instrumentation・外部変更・data mutationの前に権限を確認する。

## 修正と検証

bug patternを通るtest seamがあれば、最小再現を修正前にfailing regression testにする。flakyのstress reproducerは決定的なseamに落とせる場合だけ通常suiteへ入れ、それ以外は診断用か隔離suiteに置き、default CIへ混ぜない。浅いseamしかない場合は無理にtestを書かず、architecture gapを記録する。

単一writerが根本原因に効く最小修正を行い、複数仮説の修正、無関係なrefactor、silent fallbackを混ぜない。high-riskな修正は必要に応じて `deep-review` へ渡す。

regression testか代替verificationと、影響範囲のfocused gateを通す。縮小前の元scenarioでも症状が再現しないことを確認する。flaky／性能では同じ試行数か時間budgetでbaselineと比較する。greenにならなければ新しい証拠で仮説を見直す。完了時に一時log、harness、debug artifactを除去するか明示した場所に隔離する。

報告には症状と期待値、red／green commandと結果、最小再現、調べた仮説と否定根拠、根本原因と修正、各検証の結果、残存riskと再発時の最初のcommandを残す。
