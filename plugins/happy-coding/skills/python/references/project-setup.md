# Python project setup

新規repoでは、対象runtime、配布形態、library／applicationの別を先に決める。特別な制約がなければ、単一の`pyproject.toml`、lockfile、local virtual environment、formatter／linter、test runnerを揃える。

`uv init` はGitも初期化することがある。Gitの作成が依頼外、または `project-protection` など別の手順が初期化を担う場合は、次の例のように `--vcs none` を指定する。既存の保護計画があれば、適用前に対象と計画の一致を再確認する。

Git管理する場合は `.gitignore` の自動生成を前提にせず、既存の除外設定を確認する。`.venv/`、`__pycache__/`、ビルド生成物などの不足分だけを許可範囲で補う。

```powershell
uv init --vcs none .
uv add --dev ruff pytest
uv sync
uv run ruff check .
uv run pytest
```

型検査は対象Python version、framework plugin、チーム経験に合わせて選ぶ。ツール名より、ローカルとCIが同じ設定・lockfile・commandを使うことを優先する。

既存repoではREADME、task runner、CIのcommandを正本とし、`python`直実行と環境管理ツール経由を混在させない。
