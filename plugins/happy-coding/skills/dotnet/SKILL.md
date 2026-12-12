---
name: dotnet
description: C#／.NETリポジトリのSDK・solution・project・build contractを読み、既存規約を尊重して実装・テスト・検証する。.NETコードの変更、環境構築、移行、ビルド診断で使う。WPF固有の画面設計はwpfを使う。
---

# .NET

[確認手順](references/project-contract.md)に沿ってrepoのSDK・target framework・solution境界・パッケージ管理・analyzer・テスト基盤・検証コマンドを特定する。変更先で有効なC#の言語版とnullable設定に合わせる。project・solution・package操作は対応する `dotnet` CLIを先に検討する。形式や言語設定の移行は依頼時に限る。

[C#実装指針](references/csharp-practices.md)に沿って例外・リソース寿命・非同期の境界を守り、DI・loggingは既存規約に従う。警告の原因を調べ、`NoWarn` やreflectionで隠さない。`!` はnullにならない根拠を説明できる場合に限る。並行性や性能が変更理由なら[並行性と性能](references/concurrency-and-performance.md)を読み、状態の所有者と計測条件を先に決める。

WPFのXAML・binding・MVVM・設定保護は `wpf`、.NET Framework 4.xの実装を残す段階移行は `dotnet-framework-bridge` へ渡す。

実行前に試験の内容と影響を許可範囲と照合する。長時間・高負荷・実環境・外部接続・外部ツールを含む場合や影響が不明な場合は[検証ガイド](../implement/references/verification-communication.md)に従い、全件実行に含まれる長い試験も事前通知する。承認済みの範囲は聞き直さず、変更に応じてrepo所定のrestore・build・test・format／analyzerを順に実行し、未実行項目を報告する。

永続規約の追加を依頼されたときだけ[ひな型](assets/AGENTS.fragment.md)を最寄りの `AGENTS.md` に合わせて統合する。formatter・analyzerで強制済みの書式は重複記載しない。
