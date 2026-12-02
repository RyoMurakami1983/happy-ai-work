---
name: wpf
description: WPFアプリのXAML、binding、resource、MVVM、UI thread、設定保護を既存構成に合わせて実装・診断する。WPF画面、ViewModel、command、validation、デスクトップ設定を扱うときに使う。一般的な.NET変更だけならdotnetを使う。
---

# WPF

target framework、WPF SDK、既存のMVVM・DI・画面遷移・リソース・UIテストの構成を確認する。一般的な.NET変更は `dotnet` へ渡す。WinUI、MAUI、Avaloniaでは各基盤の手順に従う。

[XAMLとMVVM](references/xaml-and-mvvm.md)に沿って、画面状態ごとにView・ViewModel・サービス・ドメインのどこが所有するかを決め、二重に持たない。フォーカス移動などView固有のイベントはコードビハインドで扱える。binding・command・入力検証の契約を定め、画面の寿命とDispatcher経由でUIを更新する箇所を確認する。

設定に秘密や個人情報を含むときは、[設定の保護](references/secure-config.md)に沿って、何から守るか、保存先、復旧方法を決める。資格情報をソースや通常の設定JSONに置かず、独自暗号は使わない。

ビルドと単体テストに加え、変更したbindingのエラーを実行時トレースかUIテストで確認する。入力検証、キーボード操作、DPI・テーマも変更が影響する場面で試す。
