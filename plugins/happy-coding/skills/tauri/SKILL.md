---
name: tauri
description: Tauriデスクトップアプリのfrontend／Rust境界、capability、Windows toolchain、bundle、sidecarを実装・診断・配布検証する。Tauri導入、Windows build、外部binary、installer、packaged-only failureで使う。
---

# Tauri

Tauri major、`tauri.conf.*`、frontendのpackage manager、Rust toolchain・target、capabilities、bundle targetを確認する。frontendからRust command／pluginに渡す入力・error・serializationを定め、capabilityは必要なcommand／sidecarに絞る。TypeScript単独は`typescript`、一般のRust変更は`rust`を使う。

## 起動と配布

- 初回導入・toolchainは[Windowsセットアップ](references/windows-setup.md)。proxy・CA・証明書失効確認の例外は環境固有とし、秘密値や個人pathをrepoに固定しない。
- 反復開発、生成済みEXEの確認、再ビルド時の出力置換でのアクセス拒否は[Windows開発ループ](references/windows-development-loop.md)。
- sidecarやinstallerは[配布の検証](references/sidecars-and-distribution.md)。同じ代表入力で、単体、同梱後の直接起動、Tauri経由、bundleの中身、install後の動作を切り分ける。配布判断に必要ならclean Windowsでも確認する。

dev起動・frontend build・Rust build・配布物で、確認できた段階と残る検証を報告する。

## Python sidecarの生存期間

頻繁なGUI操作で重いPythonを都度起動する場合は、常駐sidecar（アプリ／セッション単位の再利用）や軽い処理の分離を検討する。単発CLIと配布形式は用途に合わせる。[GUI起動費用と常駐processの契約](../python/references/coding-practices.md#guiから使うpythonの起動費用)を直接読み、所有者・終了時の回収、protocol、失敗時の扱いを決める。実配布物で初回起動、初回要求、継続操作の待ち時間とprocess起動数を測る。
