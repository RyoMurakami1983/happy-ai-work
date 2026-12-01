# 画面とC#ホストの互換性検証

旧画面と変更後のC#ホストの互換性が要件に含まれる場合に使う。

1. 旧版で実際に配布した JavaScript を含む画面成果物を確保し、そのまま変更後のC#ホストと組み合わせる。
2. 実画面を操作して、表示結果を期待値と照合する。
3. ホストが実際に送った JSON を、アプリで定めた旧契約の項目・型・値と照合する。
4. 検証に使った画面成果物の版やハッシュ、操作と応答を記録する。

再実行例は [Happy .NET Foundation](https://github.com/RyoMurakami1983/happy-dotnet-foundation) の WebView2 A/B 検証 `examples/Verify-WpfCoupling.ps1 -Stack WebView2`。
