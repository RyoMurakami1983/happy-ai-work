## Rust working agreement

- edition、MSRV、workspace、feature、target、`rust-toolchain`をbuild contractとして尊重する。
- 回復可能な失敗は`Result`で表し、panicと`unsafe`の範囲を局所化する。
- 不要な公開範囲、clone、allocationを増やさないが、推測で最適化しない。
- 変更に関係するテストから始め、repo所定のformat、check、Clippy、testを満たす。target buildは必須の対象と変更の影響が及ぶ対象で行う。
