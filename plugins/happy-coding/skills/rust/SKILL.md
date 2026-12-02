---
name: rust
description: Rust／Cargoリポジトリのworkspace、toolchain、feature、format、Clippy、test契約を読み、所有権・エラー・unsafe境界を保って実装またはセットアップする。RustコードやCargo設定の変更で使う。
---

# Rust

`Cargo.toml`・`Cargo.lock`・`rust-toolchain*`・`.cargo/config.toml`・CIからビルド契約（edition・MSRV・workspace・feature・target・lint）を読み、既存方針を優先する。

- library／binary・公開API・feature・target・MSRVへの影響を確認する。新規は[project-setup.md](references/project-setup.md)を読む。
- 所有権・error type・panic・`unsafe`・公開範囲は[coding-practices.md](references/coding-practices.md)の該当項目を読む。`clone`は所有権・可読性・実測コストで判断する。`unsafe`は局所化し、安全前提と検証範囲を明示する。
- focused test後はrepoの契約・順序に従いformat・check・Clippy・test・必要なtarget buildを実行する。platform依存・FFI・async runtime・featureが影響する組合せを明示・検証する。

永続規約の追加依頼時は[AGENTS.fragment.md](assets/AGENTS.fragment.md)をrepoに合わせて最寄りの`AGENTS.md`へ統合する。Tauriのfrontend連携・capability・bundle・sidecarは`tauri`へ渡す。
