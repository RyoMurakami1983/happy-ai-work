# Python GUI Eval Template

## Purpose

Python ベースの GUI / pygame / desktop tool を対象に、実装 slice の受け入れ条件を確認するための最小テンプレートです。

## When to use

- pygame などの描画ループを含むアプリを確認したい
- Python GUI / automation 周りを軽く触って評価したい
- desktop 画面の状態やイベント反応を evidence にしたい

## Basic loop

1. 対象版の起動方法を引き継ぎや対象リポジトリから確かめ、アプリを起動する
2. main window / game loop を確認する
3. contract の主要操作を 1 つずつ実行する
4. observed state と expected state を比較する
5. `PASS` / `FAIL` / `UNVERIFIED` / `REPLAN_REQUIRED` を返す

## Minimum operations for interactive slices

- loop が起動し、入力受付状態に入る
- 主要入力イベントを 1 本以上再現する
- state 変化または画面変化を観測する

## Evidence to capture

- 失敗時は再現条件と、機密を除いた画面の証拠を残す。安全に画像等を保存できなければ、実際の表示・期待との差・記録の限界を記す
- 現在の画面状態
- 入力イベントと反応
- frame / state の変化
- 期待値との差分
- 使用した runtime launch command

## Notes

- GUI automation は環境依存が強いので、最初は contract を 1 slice に絞る
- 画面認識が難しい場合は、ログや state dump と併用する
