---
name: project-protection
description: ローカルの新規フォルダ、既存repo、clone、worktreeの事故防止設定を診断し、承認した差分だけ導入する試用スキル。mainへの直接commit・pushと秘密混入の予防、GitHub作成前の開発開始、保護状態の確認に使う。
---

# Project Protection

GitHubを作る前のローカル開発にも使える試用スキル。実利用は未検証。[判断基準と検証境界](references/protection.md)を読み、信頼済み配布元の `scripts/project_protection.py` を使う。対象branchの未レビューのinstallerは実行しない。

## 計画・適用・確認

1. 対象root、AGENTS.md、branch、変更状態、既存hookと設定を読み、`plan <root>` で差分を出す。Git未作成ならフォルダを先に用意し、`--init` と初期branch `main` を計画に含める。
2. 対象、共通Git管理領域に加える資産、localの絶対 `core.hooksPath`、影響するworktree、必要ツールを示す。承認済みの範囲ならそのまま進め、未承認の適用だけ確認する。
3. `bootstrap <root> --apply <plan_hash>` にplan時と同じオプションを付ける。計画の変更や、既存hook・global/worktree設定・管理外変更との競合があれば上書きせず止める。旧 `.githooks` は[明示移行の条件](references/protection.md#旧版からの移行)に従う。
4. `doctor <root>` で再診断する。doctorは読取のみで、scan・通信をしない。設定の合否、実行検証、remote保護はそれぞれ確認できた範囲を報告する。

新しいcloneは別途導入する。linked worktreeはbranchの追跡外にある共通の実行資産を使い、doctorは各worktreeで行う。複数worktreeで共有設定を初めて変える場合は手動調整へ戻す。

## 環境と試験

Git、Python 3（標準ライブラリ）、Gitleaks 8.24以降を使う。WindowsはGit for WindowsのshとPATH上のpython、POSIXはshとpython3。ツールを無断でグローバル導入しない。

検出・故障は呼び出し箇所で模擬する。Python等を別製品名でコピー・リンクして使わない。時間切れは正規名のPython、Gitとの統合は正規のGitleaksと無害なダミーデータで試す。Windows配布・利用者実機は未検証。ARM再試験では[条件と最小手順](references/arm-validation.md)を読む。

資産の正本は `assets/`。GitHubテンプレートは変更せず、言語別CIも生成しない。既存CIと対象repoの検査入口を優先し、必要に応じて[TypeScriptの設定基準](../../../happy-coding/skills/typescript/references/project-setup.md)・[Rustの検査候補](../../../happy-coding/skills/rust/references/project-setup.md)を参照する。
