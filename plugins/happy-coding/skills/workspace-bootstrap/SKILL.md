---
name: workspace-bootstrap
description: 既存または新規repoへ Codex向け AGENTS.md と最小の品質・文書構成を安全に導入する。workspace初期化、既存repoへのCodex導入、repo template作成時に使う。
---

# Workspace Bootstrap

導入を依頼されたら、既存の指示を隠さずに新規作成できるものは再承認を求めず検証まで進める。相談・差分提案だけの依頼では書き込まない。

1. root・適用directoryのinstruction chainを`AGENTS.override.md`→`AGENTS.md`→設定済み`project_doc_fallback_filenames`で解決する。`.github/copilot-instructions.md`、対象pathに`applyTo`が適用される`.github/instructions/*.instructions.md`、近接docs、stack、build/test、CI、適用skillの`AGENTS.fragment.md`も確認する。不在sourceを推測で補わない。
2. `assets/AGENTS.md`を土台に、根拠のあるcommand・責務・優先順位・境界だけを差分にする。有効な既存指示の構造・管理内容を保ち、全文置換しない。同directoryでoverrideが有効なら隠れるAGENTSを新設提案しない。fallbackが有効なら新AGENTSのshadow影響とfallback制約を保つ統合差分を示す。override廃止／通常AGENTS移行／fallback移行は別変更として明示承認を得る。
3. Copilot指示は全文複製せず、Codexの変更／review判断を変える高重要度ルールのみ抽出する。`applyTo`の範囲をrootへ一般化せず、最寄りAGENTSまたはscope明示指示で保つ。同義を重複させず、矛盾は優先順位・scopeを確認して解消する。
4. `## Code Review Rules`は重大誤動作・data損失・権限／security境界の破れ・誤正常終了を防ぐrepo固有制約だけ少数追加する。採用済みAcceptance Criteria・decision・repo規約・外部contract・安全invariantを根拠にする。実装・CI・事故記録は必要性とscopeの証拠とし、一時workaround・検討過程・非採用挙動を恒久化しない。一般lint／style／test推奨は入れない。
5. 依頼範囲で必要なファイルに絞り、無関係な設定・依存は加えない。雛形の仮コマンドや実在しない参照先を除く。既に要件を満たすファイルは触らない。新規作成時に同名ファイルが現れたら上書きせず、内容を照合し直す。
6. 上書き・削除、有効な指示を隠す変更、依頼範囲の拡大は、対象・差分・失われる内容や影響を示し、未承認の部分だけ明示承認を求める。待つ間も独立した作成は続ける。適用後に読み戻し、指示の読み込みと優先順位、関連する最小のテストとリンクを確認し、適用・保留・未確認を伝える。
