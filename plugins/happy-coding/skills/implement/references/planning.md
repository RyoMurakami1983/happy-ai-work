# 実装内の計画

複数sliceの実依存、外部開始条件、HITL、公開契約、移行・運用、または再開可能な記録が必要なときに読む。新しいarchitectureは決めず、採用済み契約を実行可能な順序にする。

## 計画に残すもの

- 目的・AC・対象外と、実装許可の範囲・根拠となる利用者発言。計画のみの依頼なら「今回の依頼は計画のみ」と記録し、過去の実装許可があれば履歴として区別する
- ACから観測可能なbehavior、各sliceのDone、public test surface、first testとRED／GREEN（振る舞いを保つ整理やREDの成立しない文書・設定は代替検証）、acceptance commandへの対応
- `finalized_contract`がある場合はnormative source → slice / 主要な恒久targetへのtrace。exclusionsは識別子と参照だけを保持し、非採用案の責務を作り直さない
- schema、consumer/provider、外部成果物などの実依存。必要な開始条件、成立の証拠、未成立時に影響するslice
- 検証の目的・規模、合成入力／一時fixture／実環境、外部接続、所要時間の見込みと根拠（不明なら不明）、timeout/試行budget。上記の許可範囲とともに[実行直前の通知](verification-communication.md)へ渡し、予定commandと実行結果を区別する
- 実装中の変更理由と次の再開点。詳細な作業日記や全testの先書きにはしない

[PLAN template](../assets/NNN_PLAN_TEMPLATE.md)を必要な節だけ使う。slice数・HITL数は固定しない。初回はtracer bulletで縦断し、以後は価値とriskを早く観測できる順を選ぶ。確定していないsliceの並列実装はしない。

## HITLと外部前提

通常のsliceはAFKで計画する。本文の条件に照らしてHITLが必要なら、次の手順を使う。実機・外部appでの検証は利用できる手段で進め、未確認範囲を記録する。対象環境・権限などの開始条件は依存関係として扱う。

外部artifactが未着でも、依存しない許可済みsliceは進められる。外部データを捏造してgateを通さず、artifactの版・hash・互換性など契約で定めた証拠が揃うまで影響sliceは待つ。

### 本人確認の引き渡しと再開

1. 着手前に本人確認の根拠となる利用者発言または受け入れ条件、確認できる区切り、確認手順・期待結果・再開条件を対象リポジトリの計画（docs/plan/NNN_PLAN.md）に残す。
2. 自動検証後、確認対象を直接触れる状態で渡す。同じビルドの起動方法または対象の実在パス、代表操作1〜5個と期待する表示・遷移・操作感を示す。
3. 実装済み（code complete）、実行時検証済み（runtime verified）、本人確認済み（user validated）を分け、自動確認済みと本人の判断待ちを示す。自動結果だけで本人確認済みにしない。
4. 合意した本人確認・承認の条件を満たしたら、該当sliceを再開する。再現できる不具合は `debug-and-fix` へ、受け入れ条件や契約の変更は `REPLAN_REQUIRED` として前段へ戻す。確認結果・指摘・契約変更の扱いは引き渡し時に示す。

## 複数repoの照合

リポジトリ直下の `plan.md` の冒頭にあるYAMLに `dependencies.contracts.requires` がある場合だけ使う。人間向けの `docs/plan/NNN_PLAN.md` とは別。Python 3.11以上とPyYAMLを使い、以下のパスは実際のものに置き換える。

1. `python <skill>/checkpoints/contract_verify.py <repo>/plan.md` は読み取り専用。各 `path` は計画のあるディレクトリを基準とする。別のリポジトリも依頼範囲にある場合は、対象ごとに `--allow-root <path>` を追加する。
2. 登録済みのSHA-256と全件一致で `PASS`（終了値0）。基準値や照合項目がなければ `UNVERIFIED`（2）。不一致、ファイル欠落、形式エラー等は `FAIL`（1）。検査失敗の原因を調べ、外部成果物待ちなら依存部分だけ保留する。
3. 初回登録も任されている場合だけ `--init-baseline <repo>/plan.candidate.md` を加える。未登録の値を補った別名の新規ファイルを作る。`INITIALIZED`（0）は候補作成のみ。提供元の正しい版と照合し、採用した計画で通常検査をやり直す。計画のみの依頼で登録したり、不一致を登録し直して通したりしない。

`orchestrator/fleet_orchestrator.py` は実作業を行わず、通常は `NOT_RUN` を返す。明示した模擬実行の `MOCK_SUCCESS` / `MOCK_FAILURE` は実際の検証・配信の証拠に含めない。

## 移行・運用と回復

migration / operationsは計画不能の理由ではなく、明示的な保存計画が必要な条件である。影響するデータ・利用者・互換性、段階的切替、失敗検知、backup / rollbackまたはroll-forwardの根拠、回復確認commandを残す。データ削除・本番実行・権限拡張の許可を実装許可から推定しない。回復方法や公開契約の判断が未決なら設計へ戻すが、安全な調査・合成検証まで一律停止しない。

## 計画を変えるとき

順序・分割・統合の調整でAC、公開契約、採用済み構造、許可範囲、実依存、HITLと回復条件が保たれるなら、理由と検証への影響を記録して実装を続ける。取得済みの同じ実装許可を聞き直さない。既存のPASS evidenceは過去の対象版に紐づけたまま残し、変更で影響を受けるtestは再実行する。

契約自体の変更、normative source不明、未決の構造判断、追加権限は`REPLAN_REQUIRED`。影響する範囲を止め、要求・設計・許可のそれぞれの所有者へ具体的な問題と選択肢を返す。期待した振る舞いの未達は`FAIL`として同じ実装を直す。環境や比較値の不足で判定できなければ`UNVERIFIED`として再開条件を記す。

## 保存・表示・完了

[成果物規約](WORK_ARTIFACTS.md)に従う。短い計画でも後から判断が必要なら保存し、依存や人の確認を図で読む価値がある場合だけ[HTML](html-plan.md)を併用する。形式を実装の許可にしない。

旧implementation-planの`docs/plan/NNN_PLAN.md`、template由来の節、`artifacts`、HITL、finalized contractはそのまま受け取れる。機械的な再作成・番号変更は不要。参照するpathが欠けていれば所在・版を調べ、確認できない契約を埋めない。今回保存した計画がある場合だけ、すべての対象sliceがPASSしたら既存の完了記録を上書きせずPLAN_DONEへ改名する。未完了分は明示的な次のplan/handoffへ切り出し、元の全体が完了したとは報告しない。HTML併用時は正本の変更と改名に合わせ入力・リンクを再生成する。
