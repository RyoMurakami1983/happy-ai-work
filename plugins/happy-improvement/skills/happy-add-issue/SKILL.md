---
name: happy-add-issue
description: Happy AI Workの利用中に生じた軽い違和感や未成熟なfeedbackを、固定の母艦repo `RyoMurakami1983/happy-ai-work` へ低摩擦で安全にIssue化する。対象とAcceptance Criteriaが明確な実装backlogには使わない。
---

# Happy Add Issue

投稿先は`RyoMurakami1983/happy-ai-work`に固定する。作業中repoの具体的なバグ・後続作業と、母艦の対象・受入条件が明確な実装課題は`github-issue`へ渡す。

1. 気づいた場所・困りごと・望む改善を短くまとめ、必要な背景や具体例を添える。未確定の仕様や実装方法は補わない。
2. 秘密を除き、非公開repo名・顧客名・内部URL・固有の業務データを除くか匿名化する。公開可能な語で母艦の既存Issueを検索し、重複なら既存URLと接続案だけを返す。検索不能なら重複未確認の下書きを返す。
3. 投稿前に投稿先・公開範囲・タイトル・本文・既存ラベル候補を提示する。本人の承認と一致する項目は引き継ぎ、未承認項目と重要な変更だけ確認する。委譲元の説明だけで承認済みとせず、上位規則が求める操作時の確認に従う。
4. 承認済みの内容をGitHub connector、必要なら`gh`で投稿する。両方使えなければ投稿用下書きを返す。作成後はIssue URLと、必要に応じてNotionの次のタスクに置ける一歩を返す。

## 手戻りfeedback（Preview）

`implement`／`technical-design`から改善候補を受けたとき、または利用者が実装・設計で実際に起きた手戻りの候補化を求めたときだけ、[共通の整理手順](references/rework-feedback-preview.md)を読む。元の作業結果を先に返し、事実と原因仮説を分け、同じ出来事は一候補にまとめる。候補化の許可は投稿・スキル更新に広げず、Issue整理中の修正で再起動しない。試用効果は未確認。
