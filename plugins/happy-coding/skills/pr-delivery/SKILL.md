---
name: pr-delivery
description: 「マージして」「merge PR」という対象PRの明示依頼、またはマージ済みPRの「マージ後整理」を受け、最新checks・マージ結果・base同期・安全な対象branch/worktree整理・結果報告まで進める。PR作成、review、CI監視だけの依頼ではマージしない。
---

# PR Delivery

## 対象と許可

最新依頼からrepo・PR・base/head・マージ許可を確定する。「マージして」は当該PRのマージ、base同期、安全な対象branch・専用worktreeの整理まで。利用者の範囲指定を優先し、マージ済みPRの整理依頼は取り込み照合から進める。取得済みの許可は聞き直さない。skill選択・PR作成・review・CI成功・別PRの許可を流用しない。承認・アクセス拒否を迂回せず、許可された作業を続ける。自動マージ・認証・課金・security設定の変更が必要な操作は保留し、影響を伝える。

## マージと取り込み

1. repoで許可された利用者指定の方式を使う。指定なしなら規約・設定・運用で決め、指定方式を使えないときや未確定の判断だけ確認する。最新のPR状態・base/head SHA・そのheadのchecks・review/inline threads・競合を確認し、必須check失敗・未完了、未解決の重大指摘、競合で保留する。修正も依頼範囲なら最小修正と再検証から進める。
2. 関連Issueのリンク、PR本文・コミットのクローズキーワード、baseがdefaultかを確認する。マージで閉じるIssueは完了条件を差分・検証と照合し、誤って閉じるおそれがあればマージを保留する。部分対応・継続Issueは残件を確認する。
3. 明示許可があり必要な場合だけdraftを解除する。直前にheadが変わればcheckを取り直し、expected head等で確認済みSHAに限定してマージする。check回避やforce mergeをしない。キュー待ちは完了扱いにしない。
4. PRの`MERGED`、取り込まれたhead、merge SHAを、対象リモートのbase履歴と照合する。検査用merge commitを取り込みの根拠にせず、squash/rebaseはheadの祖先関係だけで判定しない。照合できなければ削除を保留する。取り込み確認後は、整理だけの依頼も含め関連Issueの実状態を読み、想定外の状態、残件、未確認を報告する。別の許可なしにIssueを更新しない。

### マージの応答が不明

タイムアウトや5xxの後は、最新のPR状態、元の処理状況、リモートbaseの先端と履歴を照合する。PR状態とbaseへの反映を分け、取り込み方式は元のheadとbase上のcommitの対応などの根拠を添え、不明ならその旨を報告する。取り込み済みなら再マージせず、`MERGED`も確認できたら依頼範囲の後続へ進む。PR記録が未確定なら更新・削除・worktree整理を保留する。

元の処理が終了し未反映、headが同じ、最新baseに対するcheck・review・競合の条件を満たす場合だけ、同じSHA・方式で1回再試行する。処理中、終了・反映が不明、再試行の応答も不明なら読み取りで照合し、追加の書き込みを止める。

## Base同期と整理

- 各操作の直前にlocal repo、全worktreeの絶対pathと使用branch、base/headの追跡先とtipを確認する。未コミット・未追跡・未push・未統合の変更、ignoreされた利用者データ、他の作業を保護する。
- 対象remoteからbaseをfetchし、base worktreeがcleanでfast-forward可能なら同期する。base未作成なら安全に作成できるか確認する。dirty・分岐・別作業中は保持する。同期が止まった場合も、整理は対象ごとの条件を証明できれば進める。
- 削除は自分の対象branchと専用worktreeに限る。default/base/shared・fork・他者所有を除き、対象tipが取り込み確認済みheadと一致し追加の未push・未統合commitがないことを確かめる。専用worktreeは他の使用や保護データがなければ外側から通常の`git worktree remove`、local branchは他worktreeで利用されていなければ`git branch -d`。条件不明や拒否は対象を保持する。強制削除・破壊的reset・stashや強制checkoutによる同期・一括削除・広範なpruneを行わない。
- remote branchは[条件付き削除](references/conditional-delete.md)に従う。確認済みrepo・唯一のpush先・単一の完全な`refs/heads/...`・取り込み確認済みの非空かつ全ゼロでない期待SHAを固定し、明示値付きleaseかサーバー側の不可分な比較削除を使う。競合・拒否・保証不能なら保持する。期待SHAの更新による再試行、省略形lease、無条件削除、forceや複数ref操作を使わない。

## 終了確認

branchの不在、worktreeの登録とpathの除去、local/remote baseのSHAとlocal baseのclean状態を結果から確認する。PRの状態・SHA、関連Issueの状態と残件、base同期、整理した対象と保持理由、未確認を報告する。途中失敗を戻すために再マージせず、判断が必要な場合だけ質問する。
