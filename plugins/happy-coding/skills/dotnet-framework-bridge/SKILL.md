---
name: dotnet-framework-bridge
description: .NET Framework 4.xのlegacy実装を残しながらモダン.NETへ段階移行する境界を設計・検証する。共有contract、netstandard、multi-target、adapter、別processのどれで橋渡しするか判断するときに使う。
---

# .NET Framework bridge

利用側ごとにtarget framework、Framework固有API・UI型・ベンダーSDKへの依存、設定、ネイティブDLLとプロセスのビット数、配布単位を確認する。[互換方式の比較](references/compatibility-options.md)に沿って `netstandard2.0`、multi-target、同一プロセスのadapter、別プロセスとのIPCを比べ、両側で動く最小の境界を選ぶ。

共有するのは両側に必要な契約・DTO・列挙型・純粋な検証に絞る。各側から共有契約への一方向の参照とし、新しいUIやアプリ層に旧実装型を持ち込まない。設定とI/Oはホストが扱い、境界には値か明示的なインターフェースを渡す。既存DLLの直接参照を暫定的に残す場合は、置き換える条件を示す。

両targetでビルドとテストを行う。代表環境では各プロセスが想定のビット数で起動し、アセンブリ・ネイティブDLL・設定を読み込めるか確認する。インストーラーを使う場合はその配置結果で試す。

全面的な書き換えや大規模なプロセス分割は `technical-design`、WPFの画面構造は `wpf`、一般的なSDK・project診断は `dotnet` へ渡す。
