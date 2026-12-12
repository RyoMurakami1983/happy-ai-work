---
name: configure-codex-home-agents-and-hooks
description: Codexホームの AGENTS.md を安全に導入・更新し、CodexのGit指示とHooksの初期設定を案内する。既存設定を残したdry-run、差分確認、バックアップ付き適用やホーム設定の見直しで使う。
---

# Home Bootstrap

`scripts/home_bootstrap.py`は`CODEX_HOME`配下、未設定なら`~/.codex/AGENTS.md`の管理マーカー内のみ追加・更新し、管理外を保つ。実homeへの変更は適用依頼がある場合に限り、coreの参照は適用依頼に含めない。skill／templateの改善はrepo成果物で扱う。templateは一時ファイルを`--target`に指定して検証できる。

## 共通方針の編集

正本は[assets/AGENTS.md](assets/AGENTS.md)。homeには普遍的な作業方針を置き、言語・framework・test command等は各repoの`AGENTS.md`へ置く。編集前に[短歌と俳句](../refine-without-losing-meaning/SKILL.md)を読み、意味・判断条件と指定の詳しさ・書式を保ち、既存の構成と調子へ統合する。「目的を把握する」は会話・repoからの判断に、「必要な情報から報告する」は伝達に適用する。

配布テンプレートだけの変更は依頼範囲とrepoの手順に従い、一時ファイルで検証する。`--template` で指定する場合も、管理マーカーは1組にし、前後には空白以外を置かない。個人のhomeを読んだり、適用の承認を求めたりしない。

## 全文確認と適用

実homeの適用依頼がある場合だけ次を行う。

1. `python scripts/home_bootstrap.py --dry-run` で対象と管理領域の差分を確かめる。変更がなければ書き込み・承認・backupは不要。
2. `--dry-run --show-full` のときだけ変更後の全文と識別値を利用者の手元に表示する。管理外の個人設定を会話や共有ログへ転載しない。重複・競合と影響、解消案を示し、対象・差分・全文を確認した本人の明示承認を得る。差分だけの了解や識別値だけで承認としない。
3. 同じ対象とテンプレートを指定し、承認した表示の末尾にある `plan_hash` を `--apply <plan_hash>` に渡す。対象・変更前・変更後が一致する再試行は承認を引き継ぐ。不一致なら再度差分を調べ、変更が必要な場合だけ新しい版を確認する。既存内容の変更は同じディレクトリに時刻付きbackupを作成してから行う。読み戻して管理領域の更新と管理外の保持を確認する。

会話への自動読込は適用結果と別に確認する。`CODEX_HOME`と優先される空でない`AGENTS.override.md`を[Codexの読込仕様](https://learn.chatgpt.com/docs/agent-configuration/agents-md)に沿って確認し、overrideの変更には許可を得る。Workでの有効性が論点なら、同じhomeが適用されるか別途確かめる。明示的なファイル読取は自動読込の証拠から除く。

## Git設定・Hooks

Git設定の依頼時だけ[Git設定ガイド](references/git-settings.md)から該当する入力欄の文面を示す。自動マージの有効化は本人が希望した場合だけ案内する。

Hooksの確認・設定を依頼された場合だけ[Hooks初期設定ガイド](references/codex-hooks.md)を読む。未設定も正常で、既定は既存設定の一覧と候補の説明まで。設定時は候補ごとの影響提示、dry-run、差分確認、明示承認、backup付き適用、Trust確認の順を守る。
