---
name: improvement-loop
description: furikaeriなどで選択済みの改善候補を、批判的に検討できる改善実験と次のタスクへ変え、Notion、GitHub Issue、skill改善などへ委譲し、採用・継続・破棄まで結果を回収する。単なる振り返り、通常タスク管理、直ちに実装するだけの依頼には使わない。
---

# Improvement Loop

利用者が選んだ改善を、小さく試して結果から採否を決める。同時に進める実験は原則1件とする。

改善が「何を良いとするか」、原則の優先順位、安全・独立性、評価基準を変える可能性がある場合は、外部writeやskill変更前に[Constitution governance](references/constitution-governance.md)を読む。

## 入力境界

- `furikaeri`などで利用者が「進める」「登録する」「指定日に実行する」のいずれかに合意した改善を扱う。候補を提示しただけでは登録しない。
- 通常の未完了作業はNotionの「次のタスク」へ戻し、このskillでは扱わない。

## ワークフロー

1. security、秘密情報、既知の失敗回数、必要権限、変更範囲をpreflightする。停止条件に該当する場合は、外部writeやdispatchより前にすべて停止する。
2. 新しい実験は[次のタスク契約](references/task-contract.md)に沿って、別の原因や何もしない選択肢と比べ、試す価値と結果の判定方法を決める。今試す価値がなければ保留または破棄する。再開時はNotionの既存台帳（`scheduled`／`executing`）から元の仮説と反証条件を復元し、同じ実験を続ける。
3. Notionを実行タスクと実験台帳の正本にする。日付指定がなければ「次のタスク」とし、次の作業日は候補に留める。GitHub Issueが必要なら技術課題はIssueで管理し、NotionにはIssueへのリンク、今回の一歩、実験記録だけを置く。
4. 外部書き込み前に、タスク、実行日、完了条件、登録先、公開範囲、送信内容を一度にpreviewし、候補ごとにユーザーの確認を得る。
5. 承認された登録先・公開範囲・送信内容・label等の指定と承認の根拠を添えて、利用可能な専門skillへ一段だけ委譲する。再帰的に`furikaeri`や`improvement-loop`を呼ばない。
6. 実行後は検証結果と判断を同じ台帳に戻す。登録、実行、効果確認を区別し、`adopted`、`continued`、`rejected`、`deferred`のいずれかで閉じる。

## Dispatch

| 改善対象 | 委譲先 |
| --- | --- |
| 対象repoを問わず、対象とAcceptance Criteriaが明確な実装backlog | `github-issue` |
| Happy AI Work利用中の軽い違和感・未成熟なfeedback | `happy-add-issue` |
| skillの作成・更新 | 公式`skill-creator` |
| skillのtrigger・workflow・成果物のbehavior評価 | `skill-eval` |
| skill構造とfrontmatter | 公式skill validator |
| plugin新設、manifest、marketplaceなど配布境界 | 公式`plugin-creator` |
| repo全体の整合 | repo固有validatorとtest |

専門skill、Notion、GitHubが利用できなければ、実行可能なdraftと次の手順を返す。利用できない機能を実行済みと報告しない。

## skill変更ゲート

一度だけの軽い違和感は、原因を確かめる「次のタスク」やfeedback候補にする。通常のskill変更は、同じ問題の再発が2回以上あり、再現scenario、期待動作、評価方法が書ける場合に始める。

観測済みまたは再現済みの秘密漏洩、破壊操作、誤った外部公開、skillが利用不能になる重大障害は即時対応の例外とする。危険な依頼を一度受けただけでは、重大障害が発生したと推定しない。

tokenやcredentialが入力に含まれる場合は値を反復せず、外部送信を止める。実際に露出した可能性があれば、対象serviceでのrevoke／rotationと影響範囲確認をユーザーへ案内するが、自動実行しない。

skill変更では編集前にbaselineと今回確かめる成果を固定し、同じscenarioでcurrentを比較する。評価用の基準を実務本文へ列挙して答え合わせさせず、必要な変更はその仕事の判断・手順として記述する。重要な変更は[評価シナリオ](references/eval-scenarios.md)に沿って`skill-eval`へ委譲する。

## 停止条件

- 1回の実行で修正iterationは最大2回。
- 同じ失敗が2回続く、必要権限がない、評価不能、変更範囲が拡大する場合は停止する。
- 再開条件と次回確認時点が具体的なら`continued`、それらが決まらない、または今進める価値がないなら`deferred`とする。
- 停止時は、完了した状態、未確認の効果、残存risk、次のタスクを分けて返す。
