---
name: python
description: Pythonリポジトリの環境・依存・lint・型検査・テスト契約を読み、既存ツールを尊重して安全に実装またはセットアップする。Pythonコード、pyproject、スクリプト、テストの変更で使う。
---

# Python

1. `pyproject.toml`、lockfile、ツール設定、README、CIからPythonのバージョンと実行入口を確認し、既存の依存管理・品質チェックを使う。新規構築の依頼時は[project-setup.md](references/project-setup.md)で最小構成を選ぶ。WindowsのsandboxでPython／uvの起動やcacheに失敗したら[windows-sandbox-and-uv.md](references/windows-sandbox-and-uv.md)の事前確認を一度行い、実行入口を判断する。
2. [coding-practices.md](references/coding-practices.md)を読み、型境界・例外処理・I/O分離・path操作を変更に適用する。型注釈とdocstringは公開境界と変更箇所を優先し、formatterの規約は設定を参照する。
3. repo所定の順序でformatter、lint、型検査、変更箇所のテストを実行し、必要に応じて全体へ広げる。CLI／scriptは終了コード・stdout／stderr・文字コード・Windows／WSLのpath差も確認する。

GUIの頻繁な入力確認・保存では重いPythonの起動を毎回繰り返さず、操作頻度とプロセスの寿命から常駐再利用や軽い処理の分離を検討する。EXE化や非同期化でも起動費用は残る。[coding-practices.mdのGUI項目](references/coding-practices.md)に従い、実配布物の初回起動と継続操作を別々に測る。単発CLIや配布形式は用途に応じて選べる。

永続的な規約追加を依頼されたら[AGENTS.fragment.md](assets/AGENTS.fragment.md)をrepoに合わせ、最寄りの`AGENTS.md`へ統合する。
