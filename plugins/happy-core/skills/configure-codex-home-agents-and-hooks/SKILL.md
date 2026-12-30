---
name: configure-codex-home-agents-and-hooks
description: Happy AI Workのホーム初期設定でCodexホームのAGENTS.mdとスキル一覧（legacy）を安全に導入・更新する。Git指示とHooksの設定、希望した場合のCodex履歴集計・TokenEconomizer環境学習の別PCへの再現にも使う。
---

# Home Bootstrap

アプリからプラグインを追加した後も、ホーム初期設定の依頼があれば、`scripts/home_bootstrap.py`（Python 3.11以上）で `CODEX_HOME`（未指定なら `~/.codex`）の次の2点をまとめて確認する。スキルの参照やテンプレートの改善だけで実homeを変更しない。

- `AGENTS.md` は管理マーカー内だけを更新し、管理外の内容を保つ。
- `config.toml` は `skills.catalog_layout` が未指定なら `"legacy"` を追加する。すべてのプラグインでスキル名を個別に列挙する設定。明示済みの値は尊重し、AGENTS.mdが最新でも表示設定を確認する。

AGENTS.mdだけの依頼では `--agents-only` を付ける。テスト用の `--target` 指定も同じく表示設定を対象外とする。

## 共通方針の編集

正本は[assets/AGENTS.md](assets/AGENTS.md)。homeには普遍的な作業方針を置き、言語・framework・test command等は各repoの`AGENTS.md`へ置く。編集前に[短歌と俳句](../refine-without-losing-meaning/SKILL.md)を読み、意味・判断条件と指定の詳しさ・書式を保ち、既存の構成と調子へ統合する。個人の参照先や端末固有の指示は管理マーカーの外に残し、配布テンプレートには含めない。

配布テンプレートだけの変更は依頼範囲とrepoの手順に従い、一時ファイルで検証する。`--template` で指定する場合も、管理マーカーは1組にし、前後には空白以外を置かない。個人のhomeを読んだり、適用の承認を求めたりしない。

## 全文確認と適用

実homeの適用依頼がある場合だけ次を行う。

1. `python scripts/home_bootstrap.py --dry-run` で対象と管理領域・表示設定の差分を確かめる。変更がなければ書き込み・承認・backupは不要。
2. `--dry-run --show-full` のときだけAGENTS.mdの変更後全文、表示設定の変更点、共通の識別値を利用者の手元に表示する。config.tomlの全文や管理外の個人設定を会話や共有ログへ転載しない。重複・競合と影響、解消案を示し、対象・差分・全文を確認した本人の明示承認を得る。差分だけの了解や識別値だけで承認としない。
3. 同じ対象・オプションとテンプレートを指定し、承認した表示の末尾にある `plan_hash` を `--apply <plan_hash>` に渡す。対象・変更前・変更後が一致する再試行は承認を引き継ぐ。不一致なら再度差分を調べ、変更が必要な場合だけ新しい版を確認する。既存内容の変更は同じディレクトリに時刻付きbackupを作成してから行う。読み戻して管理領域の更新、管理外の保持、対象とした表示設定を確認する。途中で停止したら適用済みのファイルを確認し、残りの差分だけを再提示する。

会話への自動読込は適用結果と別に確認する。`CODEX_HOME`と優先される空でない`AGENTS.override.md`を[Codexの読込仕様](https://learn.chatgpt.com/docs/agent-configuration/agents-md)に沿って確認し、overrideの変更には許可を得る。Workでの有効性が論点なら、同じhomeが適用されるか別途確かめる。明示的なファイル読取は自動読込の証拠から除く。

## スキル名の確認

ホーム初期設定後は新しいチャットの初期一覧を導入済みの名前と照合する。新規チャットを作る依頼がない場合は `codex debug prompt-input` が使えれば一覧部分だけを抽出して照合し、入力プレビューによる確認と伝える。結果には件数と不足名だけを示す。初期一覧、追加検索で見つかった名前、依頼に応じた自動選択を区別する。

## Git設定・Hooks

利用実績の集計や環境学習をホーム初期設定に含める依頼では、[利用実績と環境学習](references/usage-setup.md)を使う。通常の初期設定だけなら追加しない。別PCでは移行先で対象と起動コマンドを確認し、Trustや会話履歴を引き継がない。

Git設定の依頼時だけ[Git設定ガイド](references/git-settings.md)から該当する入力欄の文面を示す。自動マージの有効化は本人が希望した場合だけ案内する。

Hooksの確認・設定を依頼された場合だけ[Hooks初期設定ガイド](references/codex-hooks.md)を読む。未設定も正常で、既定は既存設定の一覧と候補の説明まで。設定時は候補ごとの影響提示、dry-run、差分確認、明示承認、backup付き適用、Trust確認の順を守る。
