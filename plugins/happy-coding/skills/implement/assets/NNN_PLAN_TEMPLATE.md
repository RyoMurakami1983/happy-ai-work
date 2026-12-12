# PLAN NNN

## GOAL

[達成したい状態を 1-2 文で固定する]

## Success Criteria

- [観測可能な完了条件]
- [観測可能な完了条件]

## Out of Scope

- [今回やらないこと]

## Implementation Permission / Command Status

- 実装許可: [対象・範囲・根拠となる利用者発言。未取得なら未取得]
- Command status: [確認済み既存command / 作成予定・未実行。検証予定と実績を区別]

## Progress

- [ ] Bootstrap / 前提確認
- [ ] Slice 1: [最初の tracer bullet]
- [ ] Slice 2: [次の user-visible behavior]
- [ ] Completion handoff

## Design Artifacts / Fixed Decisions

- [責務を置く module / component]
- [触らない境界]
- [public interface / test surface]

## Finalized Contract / Target Trace（該当時だけ）

設計handoffに`finalized_contract`がある場合だけ、採用済みnormative source、短いexclusion ID、主要な恒久targetからsourceへの対応を記録する。比較案のない局所変更ではこのsectionを省略する。

## Behavior List

- [ ] [public interface 経由で観測する振る舞い]
- [ ] [境界値または失敗系]
- [ ] [security boundary が関係する場合の確認]

## Vertical Slices

通常はAFK。HITLは利用者の依頼または合意済み受け入れ条件が、人による確認・承認を完了条件として明示する場合だけ使う。

振る舞いを保つ整理やREDの成立しない文書・設定では、First test〜GREENを既存テストや出力比較などの検証方法と期待結果に置き換える。

### Slice 1: [slice 名]

- Type: [AFK / 明示された受け入れ条件がある場合はHITL]
- Depends on: [依存するslice。なければなし]
- Done: [この slice が終わったと判断する状態]
- Test surface: [public interface / test seam]
- First test: [最初に書く test 観点]
- RED command: `[command]`
- RED expectation: [期待する失敗理由]
- GREEN command: `[command]`
- Acceptance command: `[command]`
- Out of scope: [この slice ではやらないこと]

#### HITL Review Contract（明示された場合だけ）

- Basis: [利用者の発言または合意済みの受け入れ条件]
- Reviewable milestone: [利用者が直接操作できる状態]
- Launch: `[同じbuildを起動するcommandまたは手順]`
- Review actions: [利用者が行う代表操作]
- Expected observations: [操作後に観測すべき結果]
- Resume condition: [feedback、承認、または再計画の条件]

### Slice 2: [slice 名]

- Type: [AFK / 明示された受け入れ条件がある場合はHITL]
- Depends on: [依存するslice。なければなし]
- Done: [この slice が終わったと判断する状態]
- Test surface: [public interface / test seam]
- First test: [最初に書く test 観点]
- RED command: `[command]`
- RED expectation: [期待する失敗理由]
- GREEN command: `[command]`
- Acceptance command: `[command]`
- Out of scope: [この slice ではやらないこと]

#### HITL Review Contract（明示された場合だけ）

- Basis: [利用者の発言または合意済みの受け入れ条件]
- Reviewable milestone: [利用者が直接操作できる状態]
- Launch: `[同じbuildを起動するcommandまたは手順]`
- Review actions: [利用者が行う代表操作]
- Expected observations: [操作後に観測すべき結果]
- Resume condition: [feedback、承認、または再計画の条件]

## Dependencies / Start Conditions（必要な場合）

[実依存と、未成立条件・影響slice・担当・再開の証拠。実装許可と外部の開始条件を分ける]

## Order Rationale

- [なぜこの順序で進めるか]
- [依存関係やリスク低減の観点]

## Risks / Unknowns

- [残っている判断や注意点。なければ「なし」]

## Artifacts

```yaml
artifacts:
  - docs/plan/NNN_PLAN.md
```

保存済みPRD / design等が実在する場合だけ、そのpathも追加する。

## Return Conditions

- FAIL: [未達を確認し、同じ plan のまま implement に戻す条件]
- UNVERIFIED: [未確認の条件・理由・再開に必要な環境や証拠]
- Plan adjustment: [契約・依存・許可を保った順序・分割の変更と検証への影響]
- REPLAN_REQUIRED: [要求 / 構造・公開契約 / 許可の所有者へ戻す条件]
