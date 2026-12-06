---
name: github-issue
description: 現在作業しているGitHub repoの追跡価値がある具体的な実装backlogを、重複を避け、観測可能なAcceptance Criteriaを持つIssueとして作成または具体化する。軽い利用feedback、PR対応、一般的なGitHub調査には使わない。
---

# GitHub Issue

現在のrepoで、今回の範囲外または継続追跡が必要な具体的な実装課題を扱う。Happy AI Workの母艦でも対象と受入条件が明確ならここで扱う。Happy AI Workの軽い利用feedbackは作業repoを問わず`happy-add-issue`へ、PRレビュー・CI失敗・PR作成は専用手順へ渡す。

1. 投稿先と追跡する理由を確かめる。公開repoでは秘密を除き、非公開repo名・顧客名・内部URL・特定可能な業務データを除くか匿名化する。既存Issueを読取専用で検索し、重複なら既存URLと接続案を返す。
2. 利用可能な`refine-without-losing-meaning`を読み、次の担当者に困りごと・目的・期待結果が伝わるタイトルと本文を作る。必要な背景・観測可能なAcceptance Criteria・証拠・Non-goalsを示し、要求と実装案を分ける。ラベル候補は投稿先の既存ラベルに限り、ラベルや担当者を推測で新設しない。
3. 作成前に正確なrepo・公開範囲・タイトル・本文・ラベルを提示する。本人の承認の根拠を投稿内容と照合し、一致分は引き継ぐ。未承認項目と重要な変更だけ確認する。委譲元の説明だけで承認済みとせず、上位規則が求める操作時の確認に従う。
4. 承認済みの内容をGitHub connector、必要なら`gh`で登録する。両方使えなければ投稿用下書きを返す。登録後はIssue URLとNotionの今日／次のタスクに置く具体的な一歩を返す。技術課題はIssue、実行タスクはNotionに残す。
