# 申請点検表

## 配布方式ごとの入口

- [MSIX](https://learn.microsoft.com/en-us/windows/apps/publish/store-readiness-checklist) — 製品 ID 画面の Name・Publisher・PublisherDisplayName と生成済み manifest、予約名と表示名を照合。Release、対象 OS・CPU、依存関係、4区分の版と予約末尾、更新時の新旧大小、実行ファイル、必要最小限の権限と制限付き機能の説明を確認。Store 署名とローカル試験署名を区別。
- [MSI / EXE](https://learn.microsoft.com/en-us/windows/apps/publish/publish-your-app/msi/app-package-requirements) — バージョン固定の HTTPS 直リンク、配布後の同一性、単体で完結するインストーラー、同梱 PE を含む信頼された署名、無人導入の引数・終了コード、対象 CPU と言語を確認。MSIX 固有の欄は課さない。

## 共通

- [申請](https://learn.microsoft.com/en-us/windows/apps/publish/) — アカウント確認・名称予約・対象市場・価格・公開時期・カテゴリ・対象年齢・サポート先・必要な申告・審査用操作とテストアカウント。更新は前回承認時からの変更を確認。
- 製品名が未確定、変更、衝突の疑いがあるときは用途、読み、表記違い、同分野製品、対象国の商標と拡張子を確認。予約だけで権利を保証しない。未照会と該当なしを分ける。
- 掲載言語ごとの説明、現行版の実画面、素材の権利・実形式・寸法を照合。採用図案がアプリ・関連ファイル・掲載画像で一貫し、縮小時と明暗背景でも識別できるか確認。
- [ポリシー](https://learn.microsoft.com/en-us/windows/apps/publish/store-policies) — 実装・SDK・外部送信と開示の一致、公開 URL への匿名アクセスを確認。Win32 等は収集なしでもプライバシーポリシー URL が必要。課金やサインインなどは該当時だけ調べる。
- クリーン環境で導入・起動・主要機能・関連付け・削除を確認。更新は既存データと設定を保った移行も試す。キーボード・読み上げ、該当する Windows App Certification Kit の結果を記録。古い版の合格は現行版の証拠にしない。
