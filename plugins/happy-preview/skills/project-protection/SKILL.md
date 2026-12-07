---
name: project-protection
description: ローカルの新規フォルダ、既存repo、clone、worktreeの事故防止設定を診断し、承認した差分だけ導入する試用スキル。mainへの直接commit・pushと秘密混入の予防、GitHub作成前の開発開始、保護状態の確認に使う。
---

# Project Protection

GitHub作成前のローカル開発にも使える試用版。[判断基準と検証境界](references/protection.md)を読み、信頼済み配布元の `scripts/project_protection.py` を使う。対象branchの未レビューinstallerは実行しない。

1. 対象root・AGENTS.md・branch・変更状態・既存hookと設定を確認し、`plan <root>` で差分を出す。Git未作成ならフォルダを用意し、`--init` と初期branch `main` を計画に含める。
2. 対象、共通Git管理領域の追加資産、localの絶対 `core.hooksPath`、影響するworktree、必要ツール、Gitleaksの検出先と必要時の取得先・版・配置先を示し、未承認の適用だけ確認する。
3. 計画と同じオプションで `bootstrap <root> --apply <plan_hash>` を実行する。互換Gitleaksを再利用し、不足時は承認済みの公式版をGit管理領域に用意する。フックと同じ探索処理で起動を確認してから有効化する。準備・起動に失敗したらGit設定を保全して停止する。計画変更や既存hook・global/worktree設定・管理外変更との競合があれば上書きせず止める。旧 `.githooks` は[明示移行の条件](references/protection.md#旧版からの移行)に従う。
4. 適用後は各worktreeで `doctor <root>`。doctorは読取専用でGitleaksの版だけを起動確認し、scan・通信を行わない。設定の合否・Gitleaks起動・実行検証・remote保護は確認できた範囲をそれぞれ報告する。

cloneごとに導入する。linked worktreeはbranchの追跡外にある共通の実行資産を使う。複数worktreeで共有設定を初めて変える場合は手動調整へ戻す。

## 環境と試験

Git、Python 3（標準ライブラリ）、Gitleaks 8.24以降を使う。Gitleaksの管理版はWindows・Linux・macOSのx64／ARM64向けを用意する。WindowsはGit for WindowsのshとPATH上のpython、POSIXはshとpython3。ツールのグローバル導入は承認を得る。

検出・故障は呼び出し箇所で模擬する。実行ファイルを別製品名へコピー・改名・リンクして使わない。時間切れは正規名のPython、Git連携は正規のGitleaksと無害なダミーデータで試す。Windows配布・利用者実機は未検証。ARM再試験は[条件と最小手順](references/arm-validation.md)を読む。

`assets/` が正本。GitHubテンプレートは変更せず、言語別CIは生成しない。既存CIと対象repoの検査入口を優先し、必要に応じて[TypeScriptの設定基準](../../../happy-coding/skills/typescript/references/project-setup.md)・[Rustの検査候補](../../../happy-coding/skills/rust/references/project-setup.md)を参照する。
