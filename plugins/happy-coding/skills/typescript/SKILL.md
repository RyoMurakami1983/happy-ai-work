---
name: typescript
description: Node.jsやフロントエンドのTypeScript／TSXを試作・実装・セットアップする。既存の依存管理やビルド設定を尊重し、型と実行時の入力を検証する。
---

# TypeScript

既存プロジェクトでは対象パッケージとワークスペースのlockfile、`package.json` の `packageManager`・scripts、`tsconfig*.json`、CIから実行方法と型・モジュール設定を特定する。機能変更ではツール構成を維持する。単発の試作は手元のツールで必要な動作を試す。新規構築や依存変更では[セットアップ手順](references/project-setup.md)を参照する。

公開APIの型を明示し、外部入力は実行時に検証する。不明な型は `unknown` から絞り込む。ESM／CJSの境界を確認し、browser・Node.js・edgeの固有APIは共有層の外に置く。詳細は[実装指針](references/coding-practices.md)を参照する。

対象のテスト・型検査・lint・ビルドを既存の手順で依存順に実行する。クリーンインストールの検証ではlockfileを固定する。手順がない試作でも型検査と代表入力・異常入力での動作を別々に確認する。型を取り除いて実行できても型検査済みとはしない。確認できなかった点と影響を伝える。

TauriのRust連携・capability・bundle・sidecarは `tauri` へ渡す。永続規約の追加を依頼されたときだけ[ひな型](assets/AGENTS.fragment.md)をrepoに合わせ、最寄りの `AGENTS.md` に統合する。
