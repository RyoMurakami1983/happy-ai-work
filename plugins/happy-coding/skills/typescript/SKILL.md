---
name: typescript
description: TypeScript／TSXリポジトリのpackage manager、tsconfig、module方式、lint、test、build契約を読み、型安全と実行時境界を保って実装またはセットアップする。Node.jsやfrontendのTypeScript変更で使う。
---

# TypeScript

既存repoではlockfileと `package.json` の `packageManager`・scriptsでツールを特定し、`tsconfig*.json` の `strict`、module方式、lint・format・test・build設定を確認する。機能変更ではツール構成を維持し、設定変更を必要な範囲に絞る。新規構築を依頼されたときだけ[セットアップ手順](references/project-setup.md)を読む。

公開APIの型を明示し、外部入力は実行時に検証する。不明な型は `unknown` から絞り込む。ESM／CJSの境界を確認し、browser・Node.js・edgeの固有APIは共有層の外に置く。詳細は[実装指針](references/coding-practices.md)を参照する。

対象test・型検査・lint・buildは既存scriptsで依存順に実行し、クリーンインストールの検証ではlockfileを固定する。

TauriのRust連携・capability・bundle・sidecarは `tauri` へ渡す。永続規約の追加を依頼されたときだけ[ひな型](assets/AGENTS.fragment.md)をrepoに合わせ、最寄りの `AGENTS.md` に統合する。
