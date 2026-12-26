# Repo quality validation

## 目的

repoの品質検証を、ローカル環境へdependencyやlockfileを追加せず、WindowsとUbuntuで同じ入口から再現可能に実行する。

## 実行

```powershell
uv run --script scripts/validate_quality.py
```

実行順、ツールの版、オプションは[品質検証スクリプト](../../scripts/validate_quality.py)を参照。PRで実行する検査は[品質ワークフロー](../../.github/workflows/quality.yml)に定義している。配布時の手順は[plugin更新の確認](../plugin-update-verification.md)を参照。

## 並列数と所要時間

単体テストの並列数は Python が利用できる論理 CPU 数で決まります。8 個以上なら 4 並列、2～7 個なら 2 並列、1 個または不明なら直列です。`--jobs` で指定した値が優先されます。実行順の影響を切り分けるときは `--jobs 1` で標準の `unittest discover` を使います。

```powershell
uv run --script scripts/validate_quality.py --jobs 4
uv run --script scripts/validate_quality.py --jobs 2
uv run --script scripts/validate_quality.py --jobs 1
```

各工程の所要時間と、時間の長い順に並べたテスト別の秒数がログに出ます。並列時は複数のテストが同時に動くため、テスト別の秒数を足すと実際の待ち時間より長くなります。単体テスト全体の比較には `unit tests:` の秒数を使います。

[並列実行スクリプト](../../scripts/parallel_tests.py) は原則として同じファイルのテストをまとめます。テストごとに作業先を分離している Git 保護と文書生成だけは、モジュールやクラスで準備・後片付けを共有しない場合に個別に配ります。Windows では高負荷時にインストーラーと Git フックで CPU の判定が異なる場合があるため、Gitleaks の導入と通常・共通フックでの実機検査を先に直列で実行します。テスト ID が重複した場合や、検出したテストと実行したテストが一致しない場合は失敗します。

### Windows on ARM での実行

ARM64 版の Python 3.14 を使います。x64 版をエミュレーションで動かすと、高負荷時に Python が CPU を AMD64 と判定することがあります。別プロセスの Git フックと判定が異なると、Gitleaks の配布物の選択が変わり、検査のスキップや照合エラーにつながります。先行する直列実行だけでは防げません。

```powershell
uv run --python cpython-3.14-windows-aarch64-none --script scripts/validate_quality.py
```

## 実機で実行できる検査

標準コマンドでは以下の条件を満たすと連携テストも実行します。結果の `skipped` には実行しなかった理由が出ます。CI などで明示したパスは自動検出より優先し、指定先の不備は失敗として扱います。

- **シンボリックリンク**　契約ファイルの参照先を調べるテストは、一時フォルダーで実際にリンクを作ります。Windows でも開発者モードなどで作成が許可されていれば動きます。
- **Git の保護**　通常のフックと共通フックの両方で、ダミーの機密情報を含むコミットと履歴のプッシュをローカルで検査します。作業ツリー外の PATH にある Gitleaks のうち、[配布情報](../../plugins/happy-coding/skills/project-protection/assets/guard.py)の実行ファイルの SHA-256 と一致するものを自動で使います。別の信頼できる実行ファイルを使う場合は `GITLEAKS_TEST_BINARY` に絶対パスを指定します。テスト用リポジトリでは起動元の Git 設定の注入を無効にし、Windows で sh が見つからなければ Git for Windows の bin をテスト中だけ PATH に追加します。
- **Windows での Gitleaks 導入**　公式 ZIP をファイル名のまま `~/.cache/happy-ai-work/gitleaks/` に置くか、`GITLEAKS_TEST_ARCHIVE` で指定します。配布情報の `gitleaks_release()` がテスト用 Python の認識するアーキテクチャに応じて版とファイル名を選びます。テストでは破損した ZIP を拒否した後、正しい ZIP で再試行し、アーカイブと展開した実行ファイルの両方の SHA-256 を検証します。テスト自体は ZIP をダウンロードしません。
- **操作説明動画**　合成素材で確認用・完成版・無音の出力を検査します。標準コマンドの一時 Python 環境には Pillow が含まれます。FFmpeg（libx264 と AAC）、FFprobe、日本語のシステムフォントが必要です。フォントを指定するときは `TUTORIAL_FONT` に絶対パスを設定します。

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
