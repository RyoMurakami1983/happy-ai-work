# Implementation Eval Checklist

1 slice の gate に使う checklist です。関係する項目だけ選びます。

## Input

- implementation handoff がある
- slice contract がある
- done 条件と非対象が見える
- public interface / test surface が見える
- RED / GREEN または代替検証と、acceptance command がある
- 差分を確認した

不足時の基本判定:

- contract が曖昧 → `REPLAN_REQUIRED`
- contract は明確で判定材料が足りない → `UNVERIFIED`。既に判明した未達は `FAIL` のまま残す

## TDD Evidence

- 新機能・不具合修正では RED を実際に見た
- RED の失敗理由が対象振る舞いと一致している
- GREEN を実際に見た
- REFACTOR 後も確認 command が通っている
- 振る舞いを保つ整理では既存testや出力の前後比較、文書・設定では適切な代替検証の期待結果と実測がある

## Requirement Fit

- 差分は今回の slice contract に直接つながっている
- 非対象を勝手に広げていない
- 受け入れ条件のどれを満たしたか説明できる

## Instruction / Artifact Finalization（finalized contractがある場合）

- 追加した主要な恒久instruction、実装責務、testがnormative sourceへ追跡できる
- 非採用案やNon-goal由来の文言だけでなく、責務、抽象化、validation branch、mock、test seamが残っていない
- 採用案にも必要なrepo規約、外部contract、安全invariantを過剰な最小化で削除していない
- source不明、decision変更、実装を左右するUnknownは`REPLAN_REQUIRED`として前段へ戻している

## Behavioral Correctness

- public interface 経由で確認している
- private method や内部 collaborator の呼び出し回数を固定していない
- 失敗系や主要な境界値を見落としていない
- 一時しのぎの silent fallback で通していない

## Test Adequacy

- 追加 test が 1 つの振る舞いに集中している
- mock は system boundary に限られている
- 自分たちが制御する内部 module を過剰に mock していない
- test が実装詳細ではなく contract を守っている

## Interactive Runtime Evidence

- interactive app なら runtime launch command で起動している
- web なら初期描画、主要操作、必要時 screenshot/trace がある
- pygame / Python GUI なら loop 起動、入力イベント、state 変化がある
- desktop なら window 捕捉、主要 control、状態表示、restart 動線がある
- build/test だけで `PASS` にしていない

## Security / Trust Boundary

- 認証、認可、外部入力、機密、外部 I/O、コマンド実行を新たにまたいでいない
- trust boundary 変更がある場合、その確認結果が残っている
- 前提が崩れた場合は `REPLAN_REQUIRED` を検討している

## Verdict Guide

### PASS

- slice contract を満たす
- RED/GREEN または代替検証と、受け入れ確認の証拠がある
- blocker が残っていない

### FAIL

- 計画や設計は明確
- 実際の結果と期待値が違う、必要な成果物がないなど、具体的な未達を確認した
- 同じ slice に戻れば前進できる

### UNVERIFIED

- 実機・比較元・外部前提などが足りず、必要な動作を判定できない
- 確認できる部分を先に済ませ、未確認の条件と再開方法を残す。必要な証拠が揃うまで全体をPASSにしない
- 合意済みの本人確認待ちは別に `HITL pending` として扱う

### REPLAN_REQUIRED

- contract が曖昧
- 採用済みの要求・AC・公開契約・構造・許可範囲と差分がずれている
- 未決の構造判断や追加権限が必要。契約を維持した順序・分割の調整はimplement内で計画を更新して継続する

## Output

- verdict を先に書く
- failed criteria は具体的に書く
- evidence はファイル、テスト、ログ、または contract 条項に紐づける
- next action は `fix` / `verify` / `replan` / `next-slice` のどれかに落とす
