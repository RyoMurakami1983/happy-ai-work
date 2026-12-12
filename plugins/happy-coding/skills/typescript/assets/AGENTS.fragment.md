## TypeScript working agreement

- lockfile、`packageManager`、package scripts、`tsconfig`、既存lint／test設定を実行契約として尊重する。
- `any`を安易に使わず、外部入力は`unknown`から実行時検証して絞り込む。
- 公開APIとexportする関数には意図が分かる型境界を置く。
- 変更先のpackageから影響先へ、repo所定の型検査、lint、test、buildを実行する。buildで同じ型検査を兼ねられるかは設定で確かめる。
