---
name: improvement-loop
description: furikaeriなどで選択済みの改善候補を、批判的に検討できる改善実験と次のタスクへ変え、Notion、GitHub Issue、skill改善などへ委譲し、採用・継続・破棄まで結果を回収する。単なる振り返り、通常タスク管理、直ちに実装するだけの依頼には使わない。
---

# Improvement Loop

利用者が進行・登録・日付指定の実行に合意した改善を、原則1件ずつ実験して採否を決める。未合意の候補は登録せず、通常の未完了作業はNotionの「次のタスク」へ戻す。

## 実験から判定まで

1. security、秘密情報、既知の失敗回数、必要権限、変更範囲を確認し、下記の停止条件に該当すれば外部writeやdispatchの前に止める。価値基準、原則の優先順位、安全・独立性、評価基準を変え得る場合は、外部writeやskill変更前に[Constitution governance](references/constitution-governance.md)を読む。
2. [次のタスク契約](references/task-contract.md)に従い、反対仮説や実行しない選択肢と比べ、最小実験と反証条件を決める。今試す価値がなければ保留または破棄する。再開時はNotionの `scheduled`／`executing` から元の仮説と反証条件を復元し、同じ実験を続ける。
3. 実行タスクと実験台帳の正本はNotionとし、日付指定がなければ「次のタスク」に置き、次の作業日は候補に留める。技術課題をGitHub Issueで管理する場合、NotionにはIssueリンク、今回の一歩、実験記録だけを置く。
4. 外部書き込み前に、タスク・実行日・完了条件・登録先・公開範囲・送信内容をまとめてpreviewし、候補ごとに利用者の確認を得る。承認された指定（label等を含む）と承認根拠を添え、下記の専門先へ一段だけ委譲する。`furikaeri` や `improvement-loop` を再帰呼び出ししない。
5. 検証結果と判断を同じ台帳へ戻す。登録・実行・効果確認を区別し、`adopted`、`continued`、`rejected`、`deferred` のいずれかで閉じる。

## 委譲先

| 改善対象 | 委譲先 |
| --- | --- |
| 対象とAcceptance Criteriaが明確な実装backlog（repo不問） | `github-issue` |
| Happy AI Work利用時の軽い違和感・未成熟なfeedback | `happy-add-issue` |
| skillの作成・更新 | 公式`skill-creator` |
| skillのtrigger・workflow・成果物のbehavior評価 | `skill-eval` |
| skill構造とfrontmatter | 公式skill validator |
| plugin新設、manifest、marketplaceなど配布境界 | 公式`plugin-creator` |
| repo全体の整合 | repo固有validatorとtest |

専門skill・Notion・GitHubが使えなければ、実行可能なdraftと次の手順を返し、未実行と伝える。

## skill変更ゲート

一度の軽い違和感は原因を確かめる「次のタスク」かfeedback候補にする。通常のskill変更は、同じ問題の再発が2回以上あり、再現scenario・期待動作・評価方法を記述できる場合に始める。観測または再現した秘密漏洩、破壊操作、誤った外部公開、skillが利用不能になる重大障害は即時対応の例外とする。危険な依頼を一度受けただけでは重大障害の発生と扱わない。

編集前にbaselineと確かめる成果を固定し、同じscenarioでcurrentを比較する。実務本文には仕事の判断・手順を書き、評価用の答えを埋め込まない。重要な変更は[評価シナリオ](references/eval-scenarios.md)に従い `skill-eval` に委譲する。

## 停止条件

- tokenやcredentialが入力にあれば値を反復せず、外部送信を止める。実際に露出した可能性があれば、対象serviceでのrevoke／rotationと影響範囲確認を利用者へ案内し、自動実行しない。
- 修正iterationは1回の実行で最大2回。同じ失敗が2回続く、必要権限がない、評価できない、変更範囲が拡大する場合は停止する。
- 再開条件と次回確認時点が具体的なら `continued` とする。決まらないか、今進める価値がなければ `deferred` とする。停止時は完了した状態、未確認の効果、残存risk、次のタスクを分けて返す。
