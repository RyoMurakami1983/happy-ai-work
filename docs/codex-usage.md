# Codex 利用履歴と TokenEconomizer の照合

Python 3.11 以上でリポジトリのルートから実行する。標準ライブラリだけを使う。

```powershell
python scripts/codex_usage.py --from 2026-12-25T00:00:00+09:00 --until 2026-12-31T00:00:00+09:00
```

開始を含み終了を含まない。時差の指定は必須。終了を省略すると起動時まで。出力の start と until は Unix 秒。特定のチャット開始フォルダだけなら `--project "C:\dev\example"` を追加する。子フォルダや同一リポジトリの別の場所は含まない。

- 通常とアーカイブの rollout を CODEX_HOME（既定は ~/.codex）から読み、~/.tokeneconomizer/repos 以下の Codex 台帳・集計前ファイルと照合する。別の保存先は --codex-home と --te-home で指定する。ログ全体をローカルで走査するので、本人が参照を許可した範囲で実行する。台帳や履歴を更新せず、出力に本文、パス、セッションIDを含めない。
- desktop、cli、subagent、other を区別する。検証用チャットや自動処理も含む。親子を単純に合算しない。セッションID単位で重複を除き、同じIDで結果が食い違う場合は先に読んだ集計を残し警告する。
- recorded は台帳に同じIDあり。undated は終了時刻不明の内数。lifetime_match、lifetime_mismatch、ledger_unknown は期間抽出前の履歴全体の累積値変化と台帳のリクエスト比較。pending は集計前ファイルのみ。unrecorded はどちらにも見つからない。未導入・対象外・実行中もあるため、フック障害と断定しない。照合元の欠損や異常時は unknown とする。
- sessions は期間内の利用または処理終了を確認した件数。turns は期間内に開始・完了した成功ターン、failed はエラー付き終了イベント。requests は本人のスレッドに属する token_usage_record の応答ID数。利用量もこの応答別の明細から集計する。明細のないセッションに限り累積利用量の変化から推計し、estimated_sessions に数える。再送を省き、期間前・分岐前の値は差分の基準にだけ使う。カウンタ低下をリセットとして扱う。no_usage は期間内の増分を確認できない件数。利用イベントのない履歴や削除された履歴、手元にない別環境の利用を復元することはできない。
- tokens は input と output の合計。cached と cache_write は入力の内数、reasoning は出力の内数。料金・節約量・人の発言数を表さない。出力中の未出現の分類や内数は省略する。
- 終了コードは正常時0、読取異常や台帳欠損などは1、引数エラーは2。warnings があるときは不完全な集計として扱う。日々の利用量は期間ごとに比較できるが、複数日にまたがるセッションの件数は足さない。

期間のふりかえりには [ふりかえり用の集計手順](../plugins/happy-improvement/skills/furikaeri/references/usage.md) を使う。
