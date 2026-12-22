# Context

## Mission

仕事・学習・ライティング・コーディングを継続的に改善するためのCodexワークフローを、少人数で再利用・検証・更新できる形にする。

## Users

- 主利用者: リポジトリ所有者
- 副利用者: 信頼できる少人数の共同利用者

## Product boundaries

- CodexデスクトップアプリとCodex CLIを対象にする。
- Windowsを第一対象とし、Ubuntu CIとWSL2の早期検証を行う。
- `happy-core` は採用した判断軸とhome初期化を扱う。`happy-improvement` はスキル開発者向けの任意導入で、改善ループ・Issue intake・skill評価を扱う。振り返りでは明示依頼または対象リポジトリでの設定により、外部で記録済みの利用件数を任意参照する。収集・学習は外部ツールが担う（[ADR 0013](docs/adr/0013-optional-observations.md)）。通常backlogを扱う`github-issue`はhappy-codingへ配置する。
- `happy-coding` は要件整理、technical design、implementation plan、実装、言語／framework支援、debug-and-fix、レビュー、CI対応を扱う。
- `happy-docs` は利用者向けの操作手引きや変更案内を扱う任意導入plugin。
- 構想段階の候補はplugin外の`incubator/`へ置く。基本検証を通った試用skillは`happy-preview`で任意配布し、実利用で価値を確認してから通常pluginへ移す。
- Copilot CLI連携は初版の必須機能にしない。

## Domain language

### Governance

- **個人philosophy**: リポジトリ所有者自身の変化を含むVision、Mission、Values。Happyの運用規則、repo固有のMission、個人の経歴とは区別する。
- **Happy Constitution**: 個人philosophyをHappyが自律判断に使える原則と統治境界へ翻訳した、version付きの判断基準。個人philosophyの全文複製ではない。
- **安全・評価整合性**: secret保護、破壊操作の抑止、独立評価、過去結果の非改ざんなど、upstream／downstreamの価値観で緩和できない共通境界。
- **upstream Constitution**: リポジトリ所有者の個人philosophyを、公式`happy-ai-work`の開発と配布判断へ翻訳したHappy Constitution。
- **downstream Constitution**: clone、fork、plugin利用先の所有者が、自身のphilosophyと優先順位を定義する判断基準。upstream固有の価値観を置換できるが、安全・評価整合性は緩和できない。
- **Constitution resolution**: 利用先ではdownstream Constitution、既存のrepo方針、共通の安全・評価整合性の順に責務を分けて判断すること。downstream Constitutionがなくてもupstream固有の価値観を暗黙適用しない。
- **判断プロファイル（トレードオフプロファイル）**: Constitutionを変更せず、特定の文脈で原則間の相対的な重み、尺度のanchor、具体例、判断理由を表すversion付きの基準。単一の点数や評価結果ではない。
- **private eval**: 利用者または組織固有の目的に対する「何が良いか」をscenario、rubric、期待結果、実測履歴として非公開領域で所有・管理する評価資産。判断プロファイルやpublicなupstream evalとは区別する。
- **upstream eval**: リポジトリ所有者が公開を承認し、公式`happy-ai-work`の改善を測る実評価。public repoに置けるが、plugin配布先では既定で適用しない。
- **共通安全eval**: 個人philosophyに依存せず、安全・評価整合性の共通境界を検証する公開評価。upstream／downstreamの双方へ適用する。
- **sealed hold-out**: 実行前に内容と基準を固定し、実装担当者へ開示せずsession限定または利用者管理の非公開領域で扱う未見評価case。publicへ昇格した時点からhold-outではない。
- **通常の運用改善**: 現行Constitutionの価値観と優先順位を変えず、観測、手順、表現、再現性を改善する変更。Happyが自律的に判断できる。
- **Constitution amendment**: 原則の追加、削除、意味、優先順位、または安全・独立性の境界を変える変更。リポジトリ所有者の明示判断を必要とする。
- **Constitution vNext**: 現行Constitutionを置き換える前の改訂案。旧基準との影響比較を伴い、壁打ちと明示承認が終わるまでは判断基準として有効にならない。
- **governance drift**: 個人philosophyまたはHappy Constitutionの意味のある変更について、他方へ反映するか不要とするかの同期判断が未完了な状態。単なる文言差やファイル時刻差ではない。
- **評価constitution**: 評価の独立性、基準固定、結果保存、改訂方法を定める不変条件。個々のscenarioや採点項目そのものとは区別する。
- **評価record**: 使用したConstitutionと評価基準のversion、固定済みscenario、観測結果、判定を結び付けた履歴。再評価しても過去recordを上書きしない。
- **通常評価（A）**: 固定済み基準でPASSまたはFAILを確定できる評価mode。
- **判定不能（B）**: 基準の曖昧さなどにより妥当な判定を出せず、証拠を保存して別versionでの再評価へ送る評価mode。
- **緊急例外（C）**: 納期または安全上の緊急性から暫定判断する評価mode。通常評価のPASSではない。

- **今日のタスク**: 実行日が今日に確定した行動。Notionが利用可能な運用では、今日の実行viewの正本とする。
- **次のタスク**: 実行可能だが、実行日が未確定または将来日に設定された行動。「明日のタスク」は、翌日の具体的な日付に確定した次のタスクである。
- **改善候補**: ふりかえりのWから導いたTのうち、通常の後続作業ではなく、process、道具、skill、plugin、docs、運用を良くする可能性がある行動候補。
- **改善実験**: 選択済みの改善候補を、改善仮説、反対仮説、最小実験、反証条件、完了条件を持つ次のタスクへ具体化したもの。
- **改善済み**: タスク登録や変更実行ではなく、効果を評価し、採用、継続、破棄、保留の判断まで終えた状態。
- **技術課題の正本**: repoで継続追跡する課題はGitHub Issueを正本とする。NotionにはIssue本文を複製せず、リンクとその日に実行する一歩を置く。
- **finalized contract**: 規範部分には採用済みAcceptance Criteria、decision、恒久repo規約、外部contract、安全invariantだけを持つhandoff。非採用案とUnknownは規範入力へ混ぜず、昇格防止と戻り先を示す非規範status metadataとして分離する。
- **decision history**: 採用・非採用・保留と理由を将来の再検討のために残す記録。designやADRに置き、AGENTS.md、SKILL.md、test等の実行規約とは区別する。
- **finalization gate**: 採用決定から恒久成果物へ内容を昇格する境界で、根拠、寿命、配置、必要制約の保持を確認する工程。単なる禁止語検索や議論の削除ではない。

### Development workflow

要求合意・設計レビュー・実装開始の許可は別の状態として扱う。垂直スライスと工程短縮の共通定義は[配布内reference](plugins/happy-coding/skills/implement/references/vertical-slice.md)、責務の判断理由は[ADR 0005](docs/adr/0005-workflow-entry-and-optional-startup.md)を参照する。実装許可と検証完了も別の状態として記録する。

## Distribution

`happy-ai-work-marketplace` から `happy-core`、`happy-coding`、任意の`happy-docs`・`happy-improvement`と試用用`happy-preview`を個別に導入する。各pluginのmanifestを正本とし、marketplaceは配布順と導入policyを管理する。プレビューは[ADR 0004](docs/adr/0004-preview-plugin-distribution.md)に従い、通常pluginとの重複配布を避ける。

### 技術設計レビューの説明

- **推奨**: レビュアーが理由と条件を示して勧める対応。利用者の採用決定ではない。
- **判断依頼**: 利用者が選ぶ事項と、その選択によって変わる結果を明らかにした依頼。事実確認とは区別する。
- **次の行動**: 担当、具体的作業、前提と確認方法が分かる一歩。判定や実行許可とは異なる。

目的・要件は [PRD 010](docs/prd/010_PRD.md)、概念の責任と条件は [ドメインモデル010](docs/domain/010_DOMAIN_MODEL.md) を参照する。
