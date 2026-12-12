# C# implementation practices

- 対象ごとの実効設定（`LangVersion`、`Nullable`、ファイルの `#nullable` など）を確認する。参照型のnull注釈が有効なら型に反映し、`!` は不変条件を説明できる場合だけ使う。注釈を使えない場合も、外部入力や戻り値のnullを境界で検査し、既存の契約どおりに扱えることをテストする。
- 公開契約と失敗可能性を型で表し、処理できない例外を握りつぶさない。
- 非同期I/Oは使える環境なら `async`／`await`、未対応なら既存の非同期方式を使う。同期ブロックを混ぜない。既存規約に従い`Async`接尾辞を付ける。
- `IDisposable`／`IAsyncDisposable`の所有者を明確にし、使える構文とAPIに合わせて `using` 文、`await using`、`try/finally` などで例外時にも解放する。
- `var`、LINQ、record、struct、classは可読性と意味で選び、流行だけで既存コードを置換しない。
- DI、Options、Configuration、Loggingはrepoのcomposition rootと既存パターンに合わせる。
- テストは内部実装ではなく公開境界の振る舞いを検証し、既存のxUnit／NUnit／MSTest等を尊重する。
