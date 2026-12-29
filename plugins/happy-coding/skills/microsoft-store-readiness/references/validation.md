# MSIX の自動検証

Python 3.10 以上の標準ライブラリで動く。下の例はこのスキルの SKILL.md があるディレクトリで実行する。入力パスは手元のものに置き換える。最初は生成済みの AppxManifest.xml を --payload なしで検査する。次に最終バンドルから展開した CPU ごとのアプリパッケージを --payload 付きで検査する。リソース専用パッケージは対象外。

```powershell
python scripts/validate_store_readiness.py unpacked/AppxManifest.xml --identity product.json --display "My App" --arch x64 --payload
```

- product.json は Partner Center の製品 ID を転記した UTF-8 の JSON ファイル。形式例は `{"Name":"Example.App","Publisher":"CN=Example","PublisherDisplayName":"Example"}`。製品ごとの手元の値を使い、未設定や仮値で本番合格にしない。--display は予約名と Properties/DisplayName を比較し、差があればローカライズも含めて確認を促す。
- --payload はマニフェストの親ディレクトリを基準に、実行ファイル、ストアロゴ、44・150 ピクセルの正方形ロゴを確認する。サイズ別画像、翻訳リソースや間接参照は、展開先と実機で別途照合する。
- 更新で同一対象を置き換えるときだけ --previous 1.0.0.0 を追加。専用拡張子は --extension .example、空白入りパスを単独引数で明示するプロジェクトでのみ --quoted を追加。省略や別のコマンド構成だけで起動失敗とは断定しない。
- 終了値 0 は指定した静的検査にエラーなし。review は人や実機の確認が残る。1 は不一致、2 は実行不能。未指定のオプションは未照合。画像は基準ロゴの PNG ヘッダーと寸法のみで、全画像の完全性や図案、表示は判定しない。ローカライズ、複数アプリ、独自の起動契約は個別確認。
- 制限付き機能の説明、公開ページ、本人申告、掲載原稿と現行機能の一致は別に点検する。生成元を直して同じ検査、MakeAppx、展開照合を繰り返し、修正前の成功版も残す。WACK、実機、アップロード、認定を代替しない。

## 仕様の確認先

- [発行者の表示名](https://learn.microsoft.com/en-us/uwp/schemas/appxpackage/uapmanifestschema/element-f-publisherdisplayname) が ms-resource: 参照の場合は、各言語で解決した値を製品 ID と照合する。参照文字列だけでは一致・不一致を判定しない。
- [外部依存](https://learn.microsoft.com/en-us/uwp/schemas/appxpackage/uapmanifestschema/element-win32dependencies-externaldependency) は MakeAppx では検査されない。WebView2 の宣言があれば名前空間、製品名、発行者、MinVersion、Optional を照合する。他製品は対応一覧で確認する。宣言だけで Store 経由の導入を保証せず、SDK のローダーとランタイムを区別する。
- [関連付け](https://learn.microsoft.com/en-us/uwp/schemas/appxpackage/uapmanifestschema/element-uap3-filetypeassociation) と [Verb](https://learn.microsoft.com/en-us/uwp/schemas/appxpackage/uapmanifestschema/element-uap3-verb) では Parameters が任意。別の書き方が成立する場合に一律に書き換えない。
