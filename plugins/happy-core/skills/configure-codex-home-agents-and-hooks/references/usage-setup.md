# 利用実績と環境学習を別PCで再現する

使用中のPCから持ち出すのは本人が選んだプロファイルだけ。Codexホーム全体、信頼登録、会話・学習データ、資格情報を複製しない。通常のホーム設定は従来どおり。次は Windows の任意設定で、適用には Python 3.11 以上、環境学習には Git と TokenEconomizer 7cdeb26 の検証済み配布物（scripts、lib、LICENSE）が必要。Pythonは一時環境を避け、今後も同じ場所から起動できるものを使う。

## プロファイル

履歴集計だけなら `{"version":1,"projects":[]}` をUTF-8のJSONで保存する。これは新しいフックを作らず、既存フックも外さない。環境学習を使う場合は projects に対象を列挙する。

- path は開発フォルダからの相対パス。key は元の learning.json の learning_roots にあるリポジトリ識別子。移行先の GitHub origin と照合する。
- 親フォルダから会話を始める場合は checkout にその下の Git フォルダ名を指定する。独立した案件を同じ親フォルダに混ぜない。
- 端末によって配置が違う場合は path と checkout を調整する。未配置、重複、想定外のorigin、既存の個別学習フック、競合する設定があれば適用を止める。対象外でも開始・終了に対象判定が走る。
- 本人の同意を得た対象の開始・終了イベントをローカルの配布物へ渡す。環境学習は会話履歴に含まれるコマンドや結果を参照する。手元の履歴・設定の管理と共有範囲に注意する。

## 確認と適用

スキルのディレクトリから実行する例。履歴集計だけなら --dev-root と --te-bundle を省略する。既存の共通方針とカタログ設定を維持する場合は --usage-only を付ける。

```powershell
$options = @('--usage-profile', $profileFile, '--dev-root', $devRoot, '--te-bundle', $bundle)
python -B scripts/home_bootstrap.py @options --dry-run --show-full
```

対象と配布物、コマンド、変更する hooks.json と learning.json の差分・変更後全文、対象なら AGENTS.md 全文をローカルで確認する。個人のフックも表示されるので、出力を共有しない。共通フックは SessionStart と SessionEnd。ユーザーが承認した同じ引数で、末尾の識別値を使う。

```powershell
python -B scripts/home_bootstrap.py @options --apply $planHash
python -B scripts/home_bootstrap.py @options --dry-run
```

再実行時の unchanged はファイルの一致を意味する。新規の設定ではCodexのHooks一覧からコマンドと対象を照合し、本人がこの2件だけを信頼する。既存の別のコマンドをまとめて信頼しない。新しい対象内外の会話で記録先を確認する。配布先は CODEX_HOME（省略時 ~/.codex）の happy-ai-work/usage。配置済みの別バージョンを自動上書きしない。第4段階の手動導入済み環境では --usage-only と --existing-runtime に既存の配置先を指定し、--te-bundle は既存配布物を指定して照合だけ行う。

履歴は配置先の codex_usage.py に --history-only と --from（時差付きISO日時）を指定して集計する。照合したいときだけ --history-only を外す。作業中の記録や以前の履歴、対象外は台帳と一致しない場合がある。
