---
name: repo-onboarding
description: 未知のリポジトリを変更せずに調査し、目的、構造、技術、build／test契約、重要境界、未確認事項の最初の地図を作る。新しいrepoへ入るときや実装前のorientationで使う。bootstrap変更は扱わない。
---

# Repository onboarding

1. 読み取り専用でrepo root・Git状態・README・docs入口・近接docsを確認する。各directoryのinstruction chainは`AGENTS.override.md`→`AGENTS.md`→`project_doc_fallback_filenames`の設定済みfallbackの順で解決する。候補ファイルの存在と実際に読み込まれた指示を区別する。空の上書きファイルが判定を左右する場合は、対象のCodexバージョンと実行経路で、起動時に表示される読み込み元や同条件での再現から、有効な指示を確認する。
2. solution・workspace・manifest・lockfile・CIから言語・runtime・依存関係とbuild／test／lintの正本を特定する。根拠のあるコマンドだけを示し、実行が必要なら安全なversion／help／test discoveryから始める。
3. 主要directory・entrypoint・public interface・data store・external integrationを概観し、代表経路を入口から出力まで追って責務境界を確認する。

上流から取り込んだrepoは、初回push・CI有効化・上流同期のpush前に、送信先の公開範囲、CIの起動条件・対象OS・重いjobの時間と費用、公開・配布処理、権限・secret参照を調べる。用途に応じて「毎回／対象変更時／配布前／不要」に整理し、残すsecurity検証・必須チェック（上流提出時はその要件も）、費用の根拠と不明点を示す。CIは起動・変更しない。

報告には目的、技術・環境、構造と入口、代表経路と責務境界、根拠付きコマンド、重要な制約とリスク、未確認事項と次に読む場所を含める。

親／home指示があっても、repo内にrepo管理の有効な`AGENTS.override.md`・`AGENTS.md`・設定済みfallbackがなければ、その事実とrepo固有のbuild／test・重大review制約を永続化する必要性を報告する。導入価値があり`workspace-bootstrap`が使えればhandoff候補にし、使えなければ必要性と専用機能の利用不可を伝える。どちらでもonboarding中は作成しない。

`AGENTS.md`・CI・hookなどの追加依頼は`workspace-bootstrap`へ分け、onboarding中に設定を変更しない。
