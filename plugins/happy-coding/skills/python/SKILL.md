---
name: python
description: Pythonリポジトリの環境・依存・lint・型検査・テスト契約を読み、既存ツールを尊重して安全に実装またはセットアップする。Pythonコード、pyproject、スクリプト、テストの変更で使う。
---

# Python

既存の環境と呼び出し元に合わせる。Pythonの版、依存管理、実行方法、検査の順序は `pyproject.toml`、ロックファイル、README、CIなど、その案件の設定から判断する。単独で完結するスクリプトに環境の新設は要らない。

公開箇所では型と例外の契約を明確にし、変更した処理と呼び出し元を確かめる。CLIでは終了コード、標準出力とエラー出力、文字コードやOS間のパスの違いも考慮する。指定の整形・lint・型検査・テストを使い、影響に応じて範囲を広げる。

- 型やI/Oの境界に迷うときは[実装上の注意](references/coding-practices.md)を参照する。
- GUIからの頻繁な呼び出しや、常駐処理の寿命・応答・障害対応の設計や変更には[起動費用と応答の扱い](references/coding-practices.md#guiから使うpythonの起動費用)を使う。保存結果が不明なまま自動再送しない。配布可否や配布版の性能は実配布物で確かめる。
- Windowsのsandboxで失敗したら[起動・書き込み・依存取得](references/windows-sandbox-and-uv.md)を切り分ける。
- 新規構築を頼まれたら[最小構成](references/project-setup.md)を選ぶ。規約の追加を頼まれたら[規約例](assets/AGENTS.fragment.md)を案件に合わせ、最寄りの `AGENTS.md` に統合する。
