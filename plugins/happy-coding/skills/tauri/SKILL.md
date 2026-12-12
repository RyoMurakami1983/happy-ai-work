---
name: tauri
description: Tauriデスクトップアプリのfrontend／Rust境界、capability、Windows toolchain、bundle、sidecarを実装・診断・配布検証する。Tauri導入、Windows build、外部binary、installer、packaged-only failureで使う。
---

# Tauri

Tauri major、`tauri.conf.*`、frontendのpackage manager、Rust toolchain・target、capabilities、bundle targetを確認する。frontendからRust command／pluginに渡す入力・error・serializationを定め、capabilityは必要なcommand／sidecarに絞る。TypeScript単独は`typescript`、一般のRust変更は`rust`を使う。

## 起動と配布

- 実行中のOSと対象OSを区別し、対象のREADME・CI・設定から手順を選ぶ。Windowsの初回導入は[セットアップ](references/windows-setup.md)、反復開発・生成済みEXE・出力置換のアクセス拒否は[開発ループ](references/windows-development-loop.md)。proxy・CA・証明書失効確認の例外は環境固有とし、秘密値や個人pathをrepoに固定しない。
- 日常の修正は変更箇所と影響する呼出し経路を確認する。例えば外部プログラム（sidecar）の入力処理なら、単体と開発版のTauri経由で同じ代表入力を試す。
- 同梱・配布の変更、配布時だけの障害、配布可否の判断は[配布の検証](references/sidecars-and-distribution.md)に沿い、対象OSの実配布物で該当段階を確かめる。

dev起動・frontend build・Rust build・配布物で、確認できた段階と残る検証を報告する。

## Python sidecarの生存期間

頻繁なGUI操作で重いPythonを都度起動する場合は、常駐sidecar（アプリ／セッション単位の再利用）や軽い処理の分離を検討する。単発CLIと配布形式は用途に合わせる。寿命の設計や性能の検証には[GUI起動費用と常駐processの契約](../python/references/coding-practices.md#guiから使うpythonの起動費用)を使う。配布可否や配布版の性能を判断する場合は実配布物で初回起動、初回要求、継続操作の待ち時間とprocess起動数を測る。
