---
name: wpf
description: WPFアプリのXAML、binding、resource、MVVM、UI thread、設定保護を既存構成に合わせて実装・診断する。WPF画面、ViewModel、command、validation、デスクトップ設定を扱うときに使う。一般的な.NET変更だけならdotnetを使う。
---

# WPF

target framework・WPF SDKと既存のMVVM・DI・画面遷移・リソース・UIテスト構成を確認する。一般的な.NET変更は `dotnet` へ渡し、WinUI・MAUI・Avaloniaは各基盤の手順に従う。

[XAMLとMVVM](references/xaml-and-mvvm.md)に沿い、画面状態ごとにView・ViewModel・サービス・ドメインから所有者を一つ決める。フォーカスなどView固有のイベントにはコードビハインドを使える。binding・command・入力検証の契約、画面の寿命、Dispatcher経由のUI更新箇所を決める。

設定に秘密や個人情報があれば、[設定の保護](references/secure-config.md)に沿って脅威・保存先・復旧方法を決める。資格情報はソースや通常の設定JSONに置かず、独自暗号を使わない。

ビルド・単体テストに加え、変更したbindingのエラーを実行時トレースかUIテストで確認する。影響する入力検証・キーボード操作・DPI・テーマも試す。
