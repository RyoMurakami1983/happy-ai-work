# Rust project setup

新規repoではbinary／library、workspaceの要否、support target、MSRV、feature方針を決める。

`cargo init` と `cargo new` はGitも初期化することがある。Gitの作成が依頼外、または [project-protection](../../project-protection/SKILL.md) など別の手順が担う場合、既存フォルダでは `cargo init --vcs none .`、新しいフォルダを作るなら `cargo new --vcs none my-app` を使う。Gitで管理する場合は既存の除外設定を確かめ、ビルド先（標準ではワークスペース直下の `/target/`）の除外がなければ許可範囲で補う。

保護計画があれば、適用前に同じ対象・オプションで再照合する。検出言語だけが変わり `plan_hash` が同じなら承認を引き継ぎ、計画が変われば差分の承認を得てから適用する。

標準的な確認候補:

```powershell
cargo fmt --check
cargo check --all-targets
cargo clippy --all-targets --all-features -- -D warnings
cargo test --all-features
```

これは既定例であり、repoがfeature combination、cross target、no-std、platform固有commandを定義している場合はそちらを優先する。libraryでは`Cargo.lock`の運用方針をrepoに合わせる。

依存追加前にfeatureとdefault featureを確認し、不要なruntime、TLS backend、platform依存を引き込まない。
