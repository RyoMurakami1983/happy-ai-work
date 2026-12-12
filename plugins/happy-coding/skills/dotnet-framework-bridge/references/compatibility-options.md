# Compatibility options

| 選択肢 | 向く状況 | 主なrisk |
| --- | --- | --- |
| `netstandard2.0` contract | 両側が対応し、共有APIを小さく保てる | 利用API制約、依存packageの非対応 |
| multi-target | 同じsourceをtarget別にcompileできる | conditional codeとtest matrixの増加 |
| adapter／facade | legacy SDKを同一processで隔離できる | runtime load、binding、bitness |
| IPC／別process | runtime、bitness、crash、security境界を分けたい | protocol、deployment、versioning、運用コスト |

共有コードの互換性と、同じプロセスで動かせるかを別々に判断する。例えばx86専用のネイティブDLLはx64プロセスのadapterには読み込めない。x86側に残して別プロセスで呼び出しても、通信する値の定義は共有できる。

共有する変換・検証は、同じ入力と明示した規則だけで結果が決まるものに限る。例えば注文番号の正規化は、大文字小文字、空白、無効値の扱いをそろえ、現在のカルチャや設定に依存させない。WPF／WinForms型、設定の読取、SDK呼び出し、DIコンテナ、ログ出力は各ホストへ置く。

## 実装後の確認

- 各targetで共有projectがcompileする。
- 新UI・アプリ層と共有契約が旧実装を直接参照しない。
- exception、null、serialization、version skewの契約がある。
- runtimeで必要なassembly／native DLL／設定が出力先に揃う。
- x86／x64、STA、COM、driver等のlegacy制約を実環境で確認する。
