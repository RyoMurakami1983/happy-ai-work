---
name: nuget-local
description: 自作NuGet packageをローカルfeedへpackし、consumer repoでsource・version・restore・buildを分離して検証する。未公開packageの動作確認、legacy packages.config、PackageReference、pack／consume失敗の切り分けで使う。
---

# Local NuGet workflow

producer／consumerを分け、ローカルのpack・consumeに限る。

1. 両repoのSDK・project形式・target framework・NuGet config・central package managementを確認する。package IDとテストversionを固定し、公開packageとの衝突・dependency confusionを防ぐ。
2. producerは[pack.md](references/pack.md)に従い、Release build→pack→nupkgの内容確認を行う。
3. consumerは[consume.md](references/consume.md)に従い、feed登録→参照追加→restore→build→testを行う。source優先順位を確認し、選ばれたsource・versionを記録する。ソース直参照とpackage経由を区別する。
4. 一時feed・config・cache・テストversionの残置／削除を明示する。

端末固有の絶対pathは共有`NuGet.Config`へcommitしない。`dotnet add package`等を優先し、project手編集はlegacy不整合の局所修正に限る。認証付きprivate feedは別の認証手順を使い、secretはconfigに書かない。
