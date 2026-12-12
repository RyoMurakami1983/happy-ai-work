# Windows sandbox and uv

Windows sandboxでは、`uv`自体がPATHにあっても、cache、managed Python、既存venvのbase interpreterがsandbox外にあり、process起動だけが失敗することがある。cache pathの変更を繰り返す前に、実行入口とpath境界を一度だけ確認する。

## Preflight

repoの`pyproject.toml`、lockfile、README、CIを確認した後、次を読む。

```powershell
Get-Command python -ErrorAction SilentlyContinue
Get-Command uv -ErrorAction SilentlyContinue
Get-Command uvx -ErrorAction SilentlyContinue
if (Test-Path -LiteralPath '.venv\pyvenv.cfg') {
    Get-Content -LiteralPath '.venv\pyvenv.cfg'
}
```

実行環境の規則とエラーの対象を照合する。実行ファイルが見つかること、base interpreterを起動できること、出力先やcacheに書けること、依存を取得できることは別々に判断する。書込み可能な範囲（writable root）の外にPythonがあっても、起動できる場合がある。

## 実行入口を選ぶ

- repo既定のrunnerと環境がsandbox内で起動できる場合は、その契約を維持する。
- Pythonの起動拒否にcache変更で再試行しない。起動できてcacheへの書込みだけが失敗したら、既存の許可済みcacheや、規則と依存契約に合う一時領域が使えるか確認する。
- sandbox外という場所やdownloadの有無だけで権限昇格を求めない。実行環境が事前承認や制限による失敗時の申請を求める場合は、その規則に従い必要な操作・対象・理由に絞って申請する。拒否を迂回しない。
- sandbox制限を避ける目的だけで`UV_CACHE_DIR`をrepo内へ変更しない。uvのproject discoveryによってcache、`.venv`、`uv.lock`などを生成し、worktreeを汚す可能性がある。
- repoがuv projectとしてlockfileを管理している場合は、その既定commandとlock契約を使う。単発toolやproject化されていないrepoでは、必要に応じて`uvx <tool>`または`uv run --no-project --with <dependency> python <script>`を使い、project metadataを生成しない。
- UTF-8のMarkdownやYAMLをWindows locale依存のscriptで読む際にencoding errorが観測された場合だけ、対象processへ`PYTHONUTF8=1`を渡す。一般的な失敗をUTF-8 modeで隠さない。

失敗後と検証後に`git status --short`で生成物を確認する。意図しないcache、lockfile、venvがあれば、今回生成したものだと確認できた対象だけを片付ける。必要な検証が成功したら、実行command、権限昇格の理由、repoに残したartifactを報告する。
