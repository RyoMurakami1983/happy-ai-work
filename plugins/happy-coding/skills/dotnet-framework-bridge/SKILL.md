---
name: dotnet-framework-bridge
description: .NET Framework 4.xのlegacy実装を残しながらモダン.NETへ段階移行する境界を設計・検証する。共有contract、netstandard、multi-target、adapter、別processのどれで橋渡しするか判断するときに使う。
---

# .NET Framework bridge

利用側ごとにtarget framework、Framework固有API・UI型・ベンダーSDK、設定、ネイティブDLLとプロセスのビット数、配布単位を確認する。[互換方式の比較](references/compatibility-options.md)で `netstandard2.0`、multi-target、同一プロセスのadapter、別プロセスとのIPCを比べ、両側で動く最小の境界を選ぶ。

共有契約はインターフェース・DTO・列挙型・純粋な検証に絞る。依存は各側から共有契約への一方向とし、旧実装型を新UI・アプリ層から隔離する。設定とI/Oはホストが扱い、境界には値か明示的なインターフェースを渡す。暫定的な既存DLLの直接参照には置換条件を示す。

両targetでビルド・テストする。代表環境（インストーラー使用時は配置後）で実際に起動した各プロセスのビット数を実測し、想定と照合する。アセンブリ・ネイティブDLL・設定の読み込みも確認する。

全面書き換え・大規模なプロセス分割は `technical-design`、WPF画面構造は `wpf`、一般のSDK・project診断は `dotnet` へ渡す。
