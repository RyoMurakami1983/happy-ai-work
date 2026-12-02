---
name: dotnet
description: C#／.NETリポジトリのSDK・solution・project・build contractを読み、既存規約を尊重して実装・テスト・検証する。.NETコードの変更、環境構築、移行、ビルド診断で使う。WPF固有の画面設計はwpfを使う。
---

# .NET

[設定の確認手順](references/project-contract.md)に沿って、対象repoからSDK、target framework、solutionの範囲、パッケージ管理、analyzer、nullable、テスト基盤と検証コマンドを特定する。project・solution・packageの操作は対応する `dotnet` CLIを先に検討し、既存形式の移行は依頼された場合に限る。

## 実装での判断

- C#では例外境界、リソースの寿命、非同期、既存のDI・logging規約を守る。警告は原因を調べ、`NoWarn` やreflectionで問題を隠さない。`!` はnullにならない理由を説明できる場合に使う。詳細は[C#実装の指針](references/csharp-practices.md)を参照する。
- 並行性や性能が変更理由なら、[並行性と性能](references/concurrency-and-performance.md)を読み、状態の所有者と計測条件を先に決める。
- WPFのXAML・binding・MVVM・設定保護は `wpf`、.NET Framework 4.xの実装を残す段階移行は `dotnet-framework-bridge` へ渡す。

## 検証と規約

実行前に[検証の通知と報告](../implement/references/verification-communication.md)を読み、全件実行に含まれる長い試験も事前に知らせる。承認済みの範囲は確認を待たず、repoの順序でrestore・build・test・format／analyzerを実行し、未実行項目を伝える。

永続規約の追加を依頼された場合だけ、[.NET規約のひな型](assets/AGENTS.fragment.md)を最寄りの `AGENTS.md` に合わせて統合する。formatterやanalyzerで強制済みの書式は繰り返さない。
