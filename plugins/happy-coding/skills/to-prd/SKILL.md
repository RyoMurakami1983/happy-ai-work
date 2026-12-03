---
name: to-prd
description: 会話と確認済み資料の文脈から目的、目的達成の条件となる要件、検証可能なAcceptance Criteriaを対応づけ、scope・制約・未確定事項とともにPRDへ整理する。何をなぜ作るかを合意・保存し、必要に応じて読解用のオフラインHTMLも作る。モデルや技術構造の設計、実装計画は扱わない。
---

# To PRD

会話と確認済み資料を根拠に、誰の問題を何のためにどこまで解決するかをPRDにまとめる。PRDは要求の正本とし、合意・観察・推定（明記）・候補を区別する。機能案から目的を逆算して合意扱いにせず、根拠のない機能・user story・判断を補わない。作り手の案と使い手の必要性が食い違うときは、発言者と観測を確かめ、未確認の内心を要件にしない。repoがあれば用語・既存機能・制約・ADRを参照し、アクセス不能なら「コードベース未確認」と記す。

## 入力とトレーサビリティ

1. 利用者・状況・問題・根拠、実現したい成果、成功条件、対象外の素材を確認する。認証・認可の変更では actor × action × resource scope のpolicy matrixで許可・拒否、tenant / organization境界、未定義roleの扱いを確認する。未決の権限項目はblocking Unknownsとして `interview-with-docs` へ戻す。
2. In Scope / Out of Scopeを記し、将来の仮定や合意済み要件の削除・範囲変更は候補に留める。資料に別の達成条件を持つ下位目的があれば上位目的に紐づける。確認済みのuser story / jobは目的を補足し、小規模変更に目的の階層を足さない。
3. 目的（実現したい状態・価値）→要件（目的達成に必要な条件）→Acceptance Criteria（受入条件、AC）の対応と出典を追える形にする。ACは前提・操作・外部から観測できる期待結果で合否を判定する。「速い」「使いやすい」等の未合意の閾値・測定条件はUnknownsへ置く。機能の受入結果と利用者価値の実証は別に記録する。
4. 各目的に必要な要件、各要件にACがあるかを照合し、孤立した要件・不足を解消するか明示する。既存IDを保持し、複数の目的・要件は `P-01` / `R-01` / `AC-01` 等のIDや対応表、小規模なら一文や箇条書きで追えるようにする。
5. 前提・依存・コードベース確認状況と既決の技術事項（Fixed Constraints）を記す。未採用の技術案は確定制約に入れない。モデル分割・値オブジェクト、architecture・module・interface・DB・API、test seam・vertical slice・実装順・実装ファイルの配置は後工程へ渡す。

未決事項と後工程から戻った要求不足は、影響する目的・要件、次工程を止めるか、確認先を添えてUnknownsに置く。回答が得られてから要求へ反映する。草案を頼まれたら保存まで進む。進め方が未指定で不足が結論を左右するときだけ、草案化か `interview-with-docs` での深掘りかを確認する。追加インタビューは同skillへ渡す。

## 成果物と確認

局所変更は短いMarkdownでよい。既存の見出しを活かし、対応を追える範囲で統合・省略する。必要なら[PRDの雛形](assets/NNN_PRD_TEMPLATE.md)を参照する。利用者の形式指定とrepo規約を優先する。複数目的の対応や関係者レビューにはオフラインHTMLの併用を推奨する。作る場合だけ[HTML PRD](references/html-prd.md)を読み、要点・対応表・必要な利用者の流れや要求の図・正本全文を用意する。正本の目的→要件→AC、対象外、根拠、合意状態、blocking Unknownsと照合し、正本変更時は入力・図も揃えて再生成する。

[共通成果物契約](../implement/references/WORK_ARTIFACTS.md#conversation-only-exceptions)に従い、既定で `docs/prd/NNN_PRD.md` に保存する（saved-by-default）。NNNは同案件のgrill / design / planと共有し、新規はrepo内の最大番号+1。用語集は[保存条件](../domain-modeling/references/CONTEXT-FORMAT.md)に従う。HTML併用時は正本を移動せず `docs/prd/NNN_presentation.json` と `docs/prd/NNN_prd/NNN_PRD.html` 等を追加する。

渡す前に、根拠のある合意事項だけが確定していること、目的→要件→観測可能なACと不足の影響を追えること、Out of Scopeが空でないこと、未決事項がUnknownsにあり、新しい技術構造や実装計画を決めていないことを確認する。blocking Unknownsが残る成果物は草案と明記し、該当要求を確定入力にせず実装を自動開始させない。

## 引き継ぎ

目的→要件→ACの対応、確定・候補・保留の根拠、制約、blocking Unknownsを渡す。成果物があれば `artifacts:` 配下に正本・派生資料を含む既知の実在パスをすべて列挙する。共通契約の会話内例外では `artifacts: conversation-only` と具体的な `exception reason:` を渡す。

- 用語・ドメインの概念や境界は `domain-modeling` へ渡し、目的・要件はPRDを参照させ、不足はPRDへ戻す。新しい構造判断は `technical-design` へ渡す。
- 採用構造が固定済みなら順序・分割は `implement` の計画段階へ渡す。[短縮条件](../implement/references/vertical-slice.md)を満たす小さく明確な変更は `implement` へ直接渡せる。
- 実装への引き継ぎでは、計画のみか実装までか、実装範囲、省略工程と理由、着手許可の状態と根拠となる利用者発言を示す。PRDの保存・合意やHTML生成は着手許可に含めない。
