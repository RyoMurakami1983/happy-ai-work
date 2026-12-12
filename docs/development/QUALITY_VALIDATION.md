# Repo quality validation

## 目的

repoの品質検証を、ローカル環境へdependencyやlockfileを追加せず、WindowsとUbuntuで同じ入口から再現可能に実行する。

## 実行

```powershell
uv run --script scripts/validate_quality.py
```

実行順、ツールの版、オプションは[品質検証スクリプト](../../scripts/validate_quality.py)を参照。PRで実行する検査は[品質ワークフロー](../../.github/workflows/quality.yml)に定義している。配布時の手順は[plugin更新の確認](../plugin-update-verification.md)を参照。

## ホームが読み取り専用の場合

Ruff と ty は `uvx --isolated` で実行するため、ホームのインストール済みツール置き場への書き込みは不要です。起動元の `uv` には、スクリプトが動く前から書き込めるキャッシュと、必要に応じて Python の取得先が要ります。

許可された既存の保存先があれば再利用します。未設定なら、次の例でリポジトリ外の一時領域を使えます（Bash）。初回は不足する Python やパッケージの取得に通信が発生します。

```bash
quality_dir=$(mktemp -d) &&
UV_CACHE_DIR="${UV_CACHE_DIR:-$quality_dir/cache}" \
UV_PYTHON_INSTALL_DIR="${UV_PYTHON_INSTALL_DIR:-$quality_dir/python}" \
uv run --script scripts/validate_quality.py
```

再実行時は同じ `quality_dir` を使います。通信なしで検査するときは、必要な版が揃った保存先を指定し、最後の行を `uv run --offline --script scripts/validate_quality.py --offline` にします。

## HTML 生成器を変更するとき

各スキルを単独でコピーできるよう、共通処理も配布時に同梱します。共通部分は [render_design.py](../../plugins/happy-coding/skills/technical-design/scripts/render_design.py) の `# Shared renderer body.` 以降で編集します。各ファイルの先頭には文書ごとの設定があります。

1. `python scripts/prepare_renderers.py ../renderer-review` で、存在しないフォルダに計画書と要求仕様書の生成器を出力します。差分を確認して、対応するスクリプトに反映します。
2. 更新した各生成器で `assets/example` の同梱例を再生成し、HTML と `validation.json` の差分を確認します。全体検査で共通部分の同期、単独実行、同梱例の鮮度を調べます。

保存時にエラーで退避先が表示されたら、再実行の前に `--check` で結果を確認し、退避先の旧版と出力を見比べます。強制終了や同時書き込みでは、2ファイルの更新が片方だけ完了する可能性があります。
