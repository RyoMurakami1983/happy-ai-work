---
name: workspace-bootstrap
description: 既存または新規repoへ Codex向け AGENTS.md と最小の品質・文書構成を安全に導入する。workspace初期化、既存repoへのCodex導入、repo template作成時に使う。
---

# Workspace Bootstrap

1. rootと対象directoryの指示を`AGENTS.override.md`→`AGENTS.md`→設定済み`project_doc_fallback_filenames`で解決する。`.github/copilot-instructions.md`、対象pathに`applyTo`が適用される`.github/instructions/*.instructions.md`、近接docs、stack、build/test、CI、適用skillの`AGENTS.fragment.md`も確認する。
2. `assets/AGENTS.md`を土台に、根拠のあるcommand・責務・優先順位・境界だけを差分にする。既存指示の構造・管理内容を保ち、上書き・全文置換は行わない。overrideで隠れる同directoryのAGENTSは提案しない。fallbackが有効なら、新AGENTSで隠れる影響と制約を保つ統合差分を示す。override廃止・通常AGENTS移行・fallback移行は別途明示承認を得る。
3. Copilot指示はCodexの変更／review判断を変える高重要度ルールに絞る。`applyTo`の範囲は最寄りAGENTSかscopeを明記した指示で保つ。重複を省き、矛盾は優先順位・scopeに従って解消する。
4. `## Code Review Rules`は重大誤動作・data損失・権限／security境界の破れ・誤正常終了を防ぐrepo固有制約だけ少数追加する。採用済みAcceptance Criteria・decision・repo規約・外部contract・安全invariantを根拠にし、実装・CI・事故記録で必要性とscopeを確かめる。一般lint／style／test推奨、一時workaround・検討過程・非採用挙動は省く。
5. 根拠と差分を提示し、承認後に必要fileだけ適用する。新規repoの`.editorconfig`・`.gitignore`・docs・PR／Issue template・CIも選択stackに必要なものに限る。無関係な設定・依存は加えない。指示読込・最小test・リンクを確認してhandoffする。
