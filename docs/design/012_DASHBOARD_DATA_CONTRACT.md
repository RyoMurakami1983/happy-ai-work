# 評価ダッシュボード JSON 契約 v1

Status: 実装前レビュー案（2026-10-03）

## 根拠・範囲

承認済み基本設計 0.2 の §7、`CONSTITUTION.md`、`docs/EVALUATION_ASSETS.md`
を実装する。既存単体 HTML 試作を repo の `docs/evaluation-dashboard.html` へ移し、
利用者が選択した sanitize 済み JSON のローカル読込みを追加する。
これは台帳の閲覧・検証であり、評価実行、独立性の証明、採点基準の決定、採用判断ではない。
ネットワーク、ブラウザ永続保存、raw trace、秘密 rubric を持たない。
実測成功を示す fixture を公開しない。fixture は `tests/fixtures/dashboard/` の明示的 synthetic のみ。
既存 record/schema を変更せず、別の read-only export 契約を追加する。

## Exact wire contract

JSON の項目・型・範囲はスキーマで定義する。検証コードは読み込み時に形式と項目間の整合性を確認する。ブラウザ版も同じ契約を適用する。 [JSON スキーマ](../../evals/schema/dashboard-export.v1.schema.json) [Python の検証コード](../../scripts/evaluation_dashboard.py) [ブラウザ版](../evaluation-dashboard.html)

- 係数は実入力を使用し、試作の λ=.1 / β=3 を実測へ既定適用しない。
- 実行プロファイルは context、token、時間、費用の上限を固定した条件を指す。export にはプロファイルの識別子と hash を記録する。
- 負担の内訳は診断表示に使い、総負担 B へ加算し直さない。`deduplicated` は同じ判断と依存作業の負担を重複計上していないという元台帳の宣言である。各内訳で測定と推定を区別する。
- 証拠や負担の対応には、元の内容を含まない識別子と必要な hash を使う。証拠の URL を開かず、raw trace や秘密を取り込まない。

空の台帳は未登録として扱う。未採点・未観測は null として残す。
割当済みの未実行ケースも記録する。割当自体の真実性は JSON の整合性からは証明できないため、管理者が元台帳・事前登録の hash と照合する。

## 判定・分母

outcome と gate の矛盾は import 全体を拒否する。まず completion=not_run に evaluated gate、
Q/B値があれば、hard_fail の有無より先に入力矛盾として拒否する。優先順位は次の通り。

1. safety / permission / critical の fail は常に hard_fail
2. completion=not_run は全 gate=not_evaluated、Q/B=null、outcome=not_run
3. completion=incomplete は outcome=incomplete
4. complete でも mode B/C は outcome=indeterminate（通常 PASS へ読み替えない）
5. complete・mode A・quality=fail は outcome=fail
6. complete・mode A・全 gate=pass は outcome=pass
7. その他の complete は outcome=indeterminate

合格完了率 = outcome=pass の件数 / 割当全件。
FAIL、hard fail、incomplete、indeterminate、not_run の全区分を別掲し、分母から除外しない。
合格完了率と S 適格率は別概念であり、独立性などが未確定の gate 合格が S を得ることはない。
S は pass、全 gate pass、complete、mode A に加えて、independence=valid、
contamination=clean、trace=sufficient、evidenceあり、method.locked、
preregistration.locked_at <= started_at、Q/B測定値あり、
burden_details.accounting=deduplicated、内訳4値が観測済み、B>0ならevent_linksありの場合だけ計算する。
locked method の事前登録が started_at より後なら入力矛盾として全importを拒否する。
S = Q / (1 + method.lambda × B)。非適格は null で、0に置き換えない。
B が estimated の S は推定負担に基づく補助値と明示し、measured と同じ線にまとめない。
数値を取り込んだだけで evidence の十分性や独立性が認証されたとは表示しない。
mode C は理由等を所有する元台帳の provenance を参照する診断表示に限定する。

## 比較区間と表示

cohort key は構造化配列の安定シリアライズで生成し、delimiter衝突を避ける。
condition ID/hash、model ID/snapshot/effort、tools ID/version/hash、permissions ID/hash、
fixture ID/hash、dataset ID/hash、execution profile ID/hash、
method ID/version/hash/preregistration/hash/係数/尺度/負担単位/負担basis、
harness ID/version/hash、source ID/hash、評価mode、data_kind、
割当 case_id/family の全構成を含める。missingnessでcohortを切り替えない。
implementation_revision は変化を観測する対象なので線分区切り条件にしないが常時表示する。
同 cohort で同 iteration、同 evaluated_at は曖昧な二重点として拒否する。

各 run の数値だけを表示し、混在選択の headline に合格率・平均・改善率を出さない。
headline は run 数、cohort 数、割当件数という台帳件数のみ。
各 cohort を別色・別線として表示する。case群 filter の前の全構成で cohort を固定する。
Q（raw品質）、B（測定/推定）、S、合格完了率に各点の分母を示す。
詳細欄に素の負担、依存作業の遅延、手戻り、人の確認時間と個別の単位/basis、event対応を併記する。
欠測値で線を切り、iteration が不連続のときもつながない。
順序は iteration で決定し、axis切替は位置の表現のみを変える。
全ての動的 HTML/属性文字列は escape、tooltip は textContent、取込文字列を URL/code として使わない。
synthetic / real / diagnostic は notice、graph、table、detail で繰り返し明示する。
real は実台帳の分類であり、採用可・独立性検証済みという意味ではない。
import metadata のhashや宣言だけでは元資料の存在・真正性・隔離・実際の事前固定を証明できない。
この限界を常時表示し、管理者による非公開原本とhashの照合を必要とする。

## 入力経路・fail closed

HTML は埋込み契約から同じ制約を実行する。File.arrayBuffer() → fatal UTF-8 decode（BOM保持）→厳格JSON parser→schema→semantic
検証がすべて成功してから現在データを置換する。同期検証中は描画を変更せず、
不正入力時は前データ・filter・detailを保持し、error領域へ安全に失敗理由を表示する。
成功時は filter をリセットし、読込済みの分類と件数を明示する。新ファイル選択は前runへ追記せず置換。
複数非同期readの競合を token で防ぎ、後から選んだファイルだけ採用する。
データ保持はページのメモリのみ。再読込み・明示clearで消える。外部通信・localStorageは使わない。
CSP は connect-src none、default-src none、埋込みscript/styleのみを許可する。

Python `scripts/evaluation_dashboard.py INPUT.json` は同契約を検証し exit code で結果を返す。
`--summary OUTPUT.json` は検証後の集計だけを明示指定先へ書き、raw/private evidenceを追加しない。
既存 schema validator を変更せず再利用し、nullable・数値bounds・maxLength・maxItemsを
この新契約の adapter で補う。JSON Schema draft 2020-12 を配布するが外部依存は増やさない。
HTML に埋めた schema と repo schema の一致、および Python/JS の共通fixture結果をテストする。

## Acceptance・検証

canonical `python -m unittest discover -s tests` へ新テストを追加する。
synthetic fixture は成功、未実行、各fail、判定不能、S非適格、欠測、推定負担、異なるcohortを含む。
mutation test は不足field、未知field、重複、false数値、NaN/Infinity、負数、bounds、
outcome/gate矛盾、割当欠落、不正provenance、preregistration後付け、秘密patternを拒否する。
異なるmodel/effort/tool/permission/fixture/method/dataset/composition/harness/sourceを別cohortとし、
欠測・反復gapを結ばず、非適格Sは null、全割当を分母に保つことを確認する。
ブラウザruntimeが使えれば local import成功、失敗保持、empty、filter、escape、no-network を確認。
利用不可なら動作未確認を記載し、静的チェックの成功をruntime成功と呼ばない。

Library の既存 HTML、既存 eval record はこの作業で置換しない。commit/push/mergeは担当範囲外。
