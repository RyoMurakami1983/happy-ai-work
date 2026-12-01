---
name: typescript
description: TypeScript／TSXリポジトリのpackage manager、tsconfig、module方式、lint、test、build契約を読み、型安全と実行時境界を保って実装またはセットアップする。Node.jsやfrontendのTypeScript変更で使う。
---

# TypeScript

既存repoではlockfileと `package.json` の `packageManager`・scriptsから使用するツールを特定する。`tsconfig*.json` の `strict`、module type、lint・format・test・build設定を読み、機能変更にツールの入れ替えや設定の全面刷新を混ぜない。新規構築を依頼された場合だけ[セットアップ手順](references/project-setup.md)を読む。

公開APIには型を示す。外部入力は実行時に検証し、型が不明なら `unknown` から絞り込む。ESM／CJSの境界を確認し、browser・Node.js・edgeの固有APIは共有層の外に置く。実装上の詳細は[コーディング指針](references/coding-practices.md)を参照する。

対象テスト・型検査・lint・buildは既存のscriptsで、repoの依存順に実行する。クリーンインストールの検証にはlockfileを固定するコマンドを使う。

Tauri固有のRust連携、capability、bundle、sidecarは `tauri` へ渡す。永続的な規約の追加を依頼された場合だけ、[TypeScript規約のひな型](assets/AGENTS.fragment.md)をrepoに合わせて最寄りの `AGENTS.md` へ統合する。
