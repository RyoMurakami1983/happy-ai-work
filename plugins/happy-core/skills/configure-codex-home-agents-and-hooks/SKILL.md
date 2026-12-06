---
name: configure-codex-home-agents-and-hooks
description: Codexホームの AGENTS.md を安全に導入・更新し、CodexのGit指示とHooksの初期設定を案内する。既存設定を残したdry-run、差分確認、バックアップ付き適用やホーム設定の見直しで使う。
---

# Home Bootstrap

`scripts/home_bootstrap.py`は`CODEX_HOME`配下、未設定なら`~/.codex/AGENTS.md`の管理マーカー内のみ追加・更新し、管理外を保つ。実homeへの変更は適用依頼がある場合に限り、coreの参照は適用依頼に含めない。skill／templateの改善はrepo成果物で扱う。templateは一時ファイルを`--target`に指定して検証できる。

## 共通方針の編集

正本は[assets/AGENTS.md](assets/AGENTS.md)。homeには普遍的な作業方針を置き、言語・framework・test command等は各repoの`AGENTS.md`へ置く。編集前に[短歌と俳句](../refine-without-losing-meaning/SKILL.md)を読み、意味・判断条件と指定の詳しさ・書式を保ち、既存の構成と調子へ統合する。「目的を把握する」は会話・repoからの判断に、「必要な情報から報告する」は伝達に適用する。

templateのみの改善はrepoの管理領域を、実homeへの適用は管理領域と周辺の個人設定を読み、意味の重複・競合を確認する。管理外の個人設定を保持し、競合箇所・影響・融合案を適用前に示す。

## 全文確認と適用

実homeでは`python scripts/home_bootstrap.py --dry-run`で差分を確認する。AGENTS.mdのtemplate更新・実home適用いずれも、書き込み前に対象pathと変更後の全文（実homeは管理外を含む）を提示し、その版への明示確認を得る。差分や作業全体への承認は代用できない。対象・全文が同じ再試行は承認を引き継ぎ、変わった場合は全文を再提示して承認を得る。

実homeの承認後、確認済みの差分に対し、同じ対象・template指定で`--apply`する。既存内容の変更時は同じdirectoryへtimestamp付きbackupを作り、適用後に管理領域の更新と管理外内容の保持を確認する。

会話への自動読込は適用結果と別に確認する。`CODEX_HOME`と優先される空でない`AGENTS.override.md`を[Codexの読込仕様](https://learn.chatgpt.com/docs/agent-configuration/agents-md)に沿って確認し、overrideの変更には許可を得る。Workでの有効性が論点なら、同じhomeが適用されるか別途確かめる。明示的なファイル読取は自動読込の証拠から除く。

## Git設定・Hooks

Git固有指示は設定の入力欄へ置く。home初回導入またはGit設定依頼時は[Git設定ガイド](references/git-settings.md)を読み、3入力欄用文面と「準備完了時に自動マージ」ONの手順を示す。設定画面を確実に自動操作できない場合は手動入力が必要と伝える。共通方針のみの更新は全文確認後、変更結果を報告する。

Hooksの確認・設定を依頼された場合だけ[Hooks初期設定ガイド](references/codex-hooks.md)を読む。未設定も正常で、既定は既存設定の一覧と候補の説明まで。設定時は候補ごとの影響提示、dry-run、差分確認、明示承認、backup付き適用、Trust確認の順を守る。
