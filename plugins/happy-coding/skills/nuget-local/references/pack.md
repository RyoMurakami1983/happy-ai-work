# ローカルパッケージの作成

1. `*.csproj`、`.nuspec`、`Directory.Build.*`、`Directory.Packages.props`、`global.json`を確認する。
2. SDK形式か従来形式か、pack対象のライブラリかを判定する。
3. パッケージIDと一意な試験版を固定し、既存の成果物を上書きしない出力先を選ぶ。
4. Releaseビルドとpackを行う。同じ条件でビルド済みなら結果を再利用する。

SDK形式でビルドを含めて実行する例。版と出力先は未使用のものに置き換える。

```powershell
dotnet pack path/to/Library.csproj -c Release -o artifacts/local-feed -p:PackageVersion=0.0.0-local.1
```

従来形式では既存の`.nuspec`、MSBuild、`nuget.exe`手順を尊重する。生成後は`.nupkg`内のID・版、対象フレームワーク、アセンブリ、依存関係、props／targets、シンボル・ソース情報を確認する。テスト用プロジェクトやアプリを誤ってpackしない。
