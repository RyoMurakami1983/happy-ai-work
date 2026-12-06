# Repo quality validation

## 目的

repoの品質検証を、ローカル環境へdependencyやlockfileを追加せず、WindowsとUbuntuで同じ入口から再現可能に実行する。

## 実行

```powershell
uv run --script scripts/validate_quality.py
```

実行順、ツールの版、オプションは[品質検証スクリプト](../../scripts/validate_quality.py)を参照。PRで実行する検査は[品質ワークフロー](../../.github/workflows/quality.yml)に定義している。配布時の手順は[plugin更新の確認](../plugin-update-verification.md)を参照。
