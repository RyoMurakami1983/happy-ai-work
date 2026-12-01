# 独立レビューと並列実装

## 独立レビュー

1. 評価対象の版を固定する。利用可能なら実装者とは別の動的subagentに、slice contract・差分・RED／GREEN／acceptance evidenceだけを渡す。
2. 評価者は実装を修正せず、verdictと根拠を先に返す。評価中の版は固定し、評価後に修正が必要なら同sliceの単一writerが担当する。
3. subagentが利用できない場合は、実装時の推論から離れて評価checklistと差分を再読する。

## 並列実装

変更対象・依存契約・統合責任を分離できる確定済みsliceを、担当者に割り当てる。各担当者に確定したslice contractとTDD loopを渡す。
