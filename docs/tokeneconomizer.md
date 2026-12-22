# TokenEconomizerの記録を振り返りに添える

たとえば「今週の作業をKPTで振り返って」と頼むと、会話から確認できる工夫や手戻りに、既に記録されたリクエスト数を添えられます。記録がなくても通常の振り返りはできます。

## 使う前に

- happy-improvementの導入だけで記録は始まりません。観測を行う外部フックと、記録を参照する設定は別々です。対象のリポジトリだけを開いたプロジェクトで試してください。
- フックは信頼したコマンドを実行し、会話の履歴やツールの実行内容を処理します。対象外の作業を同じチャットで扱わないでください。ブランチの切替では停止しません。同じoriginの別クローンやworktreeの記録も合算されます。
- 読み取りの対応範囲はPowerShell 7.2以上、GitHub.comの標準的なHTTPSまたはSSHのorigin、標準のホーム配下にあるTokenEconomizer layout 2のCodex台帳です。カスタム保存先や別形式は対象外です。CLIとデスクトップでは起動と集計をそれぞれ確認してください。

## 既に記録がある場合

一度だけなら「このリポジトリのTokenEconomizerの記録も使って振り返って」と指定します。毎回参照する場合は対象のGitルートで次の設定を確認し、未設定なら追加します。既存値を変更するときは復旧用に控えます。

```sh
git config --local --no-includes --get-all happy-improvement.tokenEconomizer
git config --local happy-improvement.tokenEconomizer true
```

「今回は会話だけで」と指定すれば読み取りを省略します。これは外部フックによる記録自体を停止する操作ではありません。

## これから記録を始める場合

[公式プラグインの手順](https://github.com/microsoft/TokenEconomizer/blob/7cdeb264383e9600445b1d86a6d5a4304a540ead/plugin/README.md)と実行コマンド、適用範囲を確認してください。通常のプラグイン登録では他のプロジェクトにもフックが及ぶ可能性があります。既にフックがある場合は二重登録しません。

### 1リポジトリでの試行例（Windows）

1. 対象の外に[確認対象の版](https://github.com/microsoft/TokenEconomizer/tree/7cdeb264383e9600445b1d86a6d5a4304a540ead)を用意し、Python 3.10以上で公式の `python scripts/build_plugin.py --out <新規の配布先>` を実行します。配布先の `tokeneconomizer` 以下を固定した場所で使います。
2. 対象のGitルートに戻ります。以下の `$bundle` は配置した `tokeneconomizer` の絶対パスです。信頼したPythonと配布物を確認し、まず現在値を控えます。

```powershell
$boot = Join-Path $bundle 'scripts/te_bootstrap.py'
python -I -X utf8 $boot cli --host codex --cwd $PWD.Path config show
python -I -X utf8 $boot cli --host codex --cwd $PWD.Path config set microskills=envfacts loopguard=off toolprune=propose repomap=off feedback=off
```

3. [公式のフック定義](https://github.com/microsoft/TokenEconomizer/blob/7cdeb264383e9600445b1d86a6d5a4304a540ead/plugin/hooks/codex-hooks.json)を基に、プロジェクトの `.codex/hooks.json` へ対象の5件だけを追加します。既存ファイルは退避し、既存項目を維持します。ローカル専用のパスをGitに含めず、追跡済みファイルとの競合時は別の検証環境を使います。プロジェクトフックではプラグイン用の環境変数に頼らず、各イベントの command と commandWindows に `python -I -X utf8 "<配布物内のte_bootstrap.pyの絶対パス>" hook --host codex` を指定します。イベントとタイムアウトは元の定義を維持します。
4. Codexで対象を開き、フックの信頼確認で追加分の実行先を照合します。承認後に新しいチャットを開始します。環境エラーからの学習に限定し、機能削減は提案まで、判定用モデル・コード地図・フィードバック依頼はオフという試行設定です。

### 動作確認

- 読み取りだけの作業を行い、対象のセッション記録が作られることを確認します。完了後に次のチャットで振り返ります。開始記録だけでは集計反映の証拠になりません。
- たとえば記録8件、計測6件、欠損2件、リクエスト17回なら「計測できた6件分で17回」と読みます。期間指定は終了時刻基準です。デスクトップで後から集計された終了時刻不明の記録は、累計に含め、期間指定では除外して別に示します。未集計・派生セッションに注意し、成功率や削減率に換算しません。
- プラグインを更新したら新しいチャットで、実際に読んだスキルが更新版か確認します。プロジェクト内の試行用コピーが配布版を隠していないかも確認してください。

## 停止・復旧

- **自動参照だけを止める**　今回初めて追加した設定は `git config --local --unset happy-improvement.tokenEconomizer` で外します。既存値があれば元に戻します。今回だけ会話を使いたい場合はその旨を指定します。
- **記録を止める**　試行したCodexを終了し、退避した設定と比較して追加した5件だけを外します。別途導入した公式プラグインを使う場合はその版の解除手順に従います。新しいチャットでフック一覧と記録の増減を確認します。試行用のスキル複製やローカル除外も試行分だけ戻します。保存済みの記録は残ります。
- 更新時は有効な版、フックのコマンド、保存形式、読み取りテストを再確認します。読み取れない場合は権限を拡張せず、会話で振り返ります。

[設計理由](adr/0013-optional-observations.md)・[スキルの参照条件と集計仕様](../plugins/happy-improvement/skills/furikaeri/references/tokeneconomizer.md)
