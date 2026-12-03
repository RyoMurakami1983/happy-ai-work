---
name: technical-design
description: 合意済みの目的・要件から、module責務、public interface、data flow、security boundary、trade-offを決め、根拠・変更シナリオ・契約を追える設計を作る。構造判断とレビューへ渡す設計資料の作成・更新に使い、必要ならアーキテクチャ・UML図入りHTMLを併用する。独立レビューの判定、実装計画、実装は扱わない。
---

# Technical Design

合意済みの目的・要件を実現する構造を決め、根拠を添えて引き継ぐ。要求はPRDまたは同等の合意記録を正本とする。業務上のモデルと不変条件は `domain-modeling`、実装順序・vertical slice・HITL/AFK・first test・RED/GREEN commandは `implement` の計画段階へ渡す。ここでは実装を始めない。

## 根拠と未解決事項

文脈、目的、要件、対象外、外部から観測できるAC、関連するrepo instructions・ADR・`CONTEXT.md`、既存コード・test、固定済み技術制約、存在するdomain model・業務ルール・不変条件・操作前後の条件を確認する。規範入力はpath・節または会話上の合意、既存ID、合意状態へ結び付ける。現行挙動、推定、提案、Unknownsは区別し、既存コードの制限を製品要件にしない。正式なPRDやモデル文書は一律の前提にしない。

不足は影響範囲、blockingか、戻り先を示す。業務事実・根拠は `interview-with-docs`、目的・要件・scope・ACは `to-prd`、用語・モデル境界・業務上の契約は `domain-modeling`。blockingな箇所は確定扱いにせず、影響しない調査・比較・草案の保存を進める。未知の仕様を設計で補わず、回答待ちは確認先と再開条件をUnknownsとhandoffに残す。外部連絡には許可を要する。候補探索では、候補の発見、意味・由来・適用範囲の確認、採用・実装に必要な整合性確認を区別し、採用時の証明を候補提示の条件にしない。入力変更時は影響するtrace・contract・構造判断を見直す。

## 必要に応じて読む資料

既存stack・単一repoの最小限の構造判断を既定とする。

- UI新設や操作・遷移の変更では、[ui-design](../ui-design/SKILL.md)のprinciplesとchecklistの該当箇所を参照する。操作とUXはその設計を正本とし、採用操作・状態・検証条件をcomponent責務と技術contractに結び付ける。十分な合意済み設計は再利用し、参照のためだけの再設計・承認待ち・必須文書を増やさない。非UI変更では起動せず、軽微な文言修正は該当箇所に絞る。
- 複数repo・別team/deploy、shared library・SDK・generated client・shared database、service/context分割・分散モノリス化には[Balanced Coupling](references/balanced-coupling.md)。大きな技術選定には[技術選定ハーネス](references/TECH_SELECTION_HARNESS.md)。既存stackで自然に実装できれば後者を省く。
- 外部技術の機能・実行環境・配布の未知が設計を左右するなら、目的・条件・対象環境・範囲を `technical-feasibility-research` へ渡す。未導入なら必要な調査を自分で進める。出典・版・確認範囲・未確認事項・推奨を要件と照合して採否と構造へ反映する。推奨、採用決定、実動作の証拠は別々に扱う。
- 複数要件・境界または明示的なレビュー引き継ぎには[レビュー可能な設計の記載ガイド](references/review-ready-design.md)。必要に応じて[設計書テンプレート](assets/technical-design.md)、[DDD用語集](references/DDD_GLOSSARY.md)、[subdomain別の実装判断](references/IMPLEMENTATION_HEURISTICS.md)を使う。
- 局所変更・単純CRUDは短いMarkdownを既定とする。新規開発や複数の責務・外部I/O・失敗状態を扱う場合は[図入りオフラインHTML](references/html-design.md)の併用を推奨する。利用者の指定とrepo規約を優先し、形式の理由を一行で残す。図は構成、クラス、処理順、状態遷移などから読者が判断する問いに合わせる。

## 構造と公開契約

1. 既存のentry pointと主要な実行経路を追い、責務、公開interface、状態、I/O、所有境界を確認する。弊害は発生条件とコード・testなどの証拠に結び付け、未観測のriskと区別する。既存の境界を優先する。
2. module/componentの責務、公開interfaceの利用・変更・追加、状態・data flow・依存方向、変更しない境界を決める。認証・認可、外部入力、機密情報、file/network/commandのtrust boundary、移行・互換性・rollbackの要否を確認する。
3. 目的・要件 → 該当するモデル責任・不変条件 → module・interface・設計判断 → ACと観測境界を双方向に辿り、要件の漏れと根拠のない追加を確認する。小変更は一文でよく、複数要件・境界は対応表やIDを使う。モデル文書がなければ業務条件を合意記録へ直接つなぎ、単純CRUDにモデル分割や全項目の記入を求めない。
4. 境界や抽象化の判断には、根拠のある変更シナリオとexpected locality（変更箇所・影響を閉じる範囲）を添える。依存方向、他の目的への波及、同時変更・互換性、改善費用を確認する。仮説は明記し、根拠がなければその旨を書く。抽象化は内部複雑性を隠して変更を局所化できるときに採用する。
5. 変更する公開操作では、不変条件の適用範囲と保証責任、事前条件、成功時の事後条件、失敗時の状態・副作用・エラーを技術contractにする。技術上の保証手段と合意済みの業務条件を区別し、正常・境界・拒否例をACと観測境界へ対応付ける。画面とC#ホストがJSONで通信するなら、画面が使う項目・型・意味だけを公開契約にし、ホストで内部モデルから組み立てる。例として合否だけなら `{"accepted": false}`、理由表示が要件なら意味を決めた `reasonCode` を追加する。内部の理由や計測が変わっても公開契約を維持できるか確かめる。
6. 非同期処理・保存では受付、処理、永続化、表示の責任境界と成功確定点を決める。負荷の高い処理を応答から分ける際も、入力保持、応答順序の逆転、重複要求、中断、結果不明からの再開のうち該当分をcontractにする。queue・transaction・debounceなどは必要な保証から選ぶ。
7. ACとcontractの保証を担当境界で実現・観測できるか、変更シナリオと依存方向は整合するか、対象技術で自然に実装でき、dependency・schema・contractの変更順に破綻がないか、blockingな未知がないかを確認する。

## 採否と確定

合意した成功条件で構造案と成立前提を比べ、証拠が足りなければ許可範囲で小さく比較検証する。根拠が揃えば一本に絞り、実証した範囲を明記する。複数案の実装を一律に始めない。重大な判断は採用案・却下案・理由・既知riskを残す。長期的な構造・互換性・移行・運用（long-lived structure／compatibility／migration／operations）に影響する判断のADRはrepo規約に従って必ず作る。

実質的な複数案、採用案変更、案固有の制約が恒久成果物に入り得る場合、設計判断に基づくAGENTS.md等の長期指示の更新には、引き継ぎ前に[採用事項の確定手順](references/finalization-contract.md)を適用する。恒久成果物に渡す判断を根拠付け、必要な比較経緯は設計書かADRへ残す。該当しない局所変更や誤記修正では省く。

## 保存と引き継ぎ

Markdown正本を保存する（saved-by-default）。既定は `docs/design/NNN_TECHNICAL_DESIGN.md`。新規のHTML併用は `docs/design/NNN_design/` に `NNN_TECHNICAL_DESIGN.md`、`NNN_DESIGN.html`、必要な図・編集元・検証記録をまとめられる。repo規約と既存公開pathを優先し、移動は依頼された場合に相対リンク・生成処理・Artifacts・既知の参照元も更新する。番号は同案件のPRD/grill/planと共有し、既存番号がなければrepo内の最大番号+1。用語集は[保存条件](../domain-modeling/references/CONTEXT-FORMAT.md)に従う。

正本の冒頭に目的、主な選択・理由・代償、重要risk、未決事項、利用者が判断することを置き、詳細の根拠・contract・AC・失敗時挙動へつなぐ。見出しは規模に合わせる。概要・詳細・HTMLの要約と図で決定状態、対象外、Unknowns、保証範囲を照合する。静的検証、図の視認、ブラウザ動作、独立レビュー、利用者評価の結果は分け、版・hash一致から意味の一致やレビューPASSを推定しない。

対象版、規範入力、trace、contract、変更・復帰の条件、仮定、blocking Unknownsと保留理由、実装で守る採用済み判断とレビューで確認してほしい点を、次の担当へ渡す。レビュー要否と理由は、利用者の依頼・repo規約に沿い、境界・互換性・安全性・業務条件への影響で判断する。小変更なら一文でよい。資料が揃った状態と独立レビューの判定、実装承認、実動作・利用効果の証明を区別する。必要な独立レビューは利用可能な `technical-design-review` か独立レビュアーへ引き継ぎ、skillの存在を前提にした呼出しや新設をしない。blockingな不足や必須レビューが残る場合は、理由と次の担当を示し、実装へ渡せる完成設計にはしない。

`artifacts:` に正本、保存済みのPRDなど関連成果物すべての実在pathを列挙し、HTML併用時はHTML、図の編集元、検証結果も含める。会話のみで完了できる条件は[共通成果物契約](../implement/references/WORK_ARTIFACTS.md#conversation-only-exceptions)に従い、適用時は `artifacts: conversation-only` と具体的な `exception reason:` を引き継ぐ。

## 手戻りfeedback（Preview）

実際の手戻り・修正指示からHappy AI Workの指示・境界・検証に再利用できる改善が見えた場合だけ、完了報告（未完了ならblockerと再開点）の後で利用可能な `happy-improvement`の`happy-add-issue`「手戻りfeedback（Preview）」へ候補を渡す。単発の好み・誤字・通常のTDDは対象外。原因をskillへ自動帰属せず、同じ出来事は工程をまたいでも一候補とし、提示・保留・辞退済みの候補は再提示しない。試用は自動投稿や完了条件にせず、候補なし・試用希望なし・`happy-add-issue`が未導入の場合は追加確認・導入待ちを増やさず元の作業を閉じる。
