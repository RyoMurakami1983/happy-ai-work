import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class WorkspaceBootstrapReviewRulesTests(unittest.TestCase):
    def read(self, relative_path: str) -> str:
        return (ROOT / relative_path).read_text(encoding="utf-8")

    def test_instruction_precedence_and_onboarding_routes(self) -> None:
        # Check declared precedence and destinations. A static test cannot prove read-only behavior.
        for name in ("repo-onboarding", "workspace-bootstrap"):
            with self.subTest(skill=name):
                body = self.read(f"plugins/happy-coding/skills/{name}/SKILL.md")
                paragraph = next(p for p in body.split("\n\n") if "project_doc_fallback_filenames" in p)
                self.assertLess(paragraph.index("AGENTS.override.md"), paragraph.index("AGENTS.md"))
                self.assertLess(paragraph.index("AGENTS.md"), paragraph.index("project_doc_fallback_filenames"))

        skill = self.read("plugins/happy-coding/skills/repo-onboarding/SKILL.md")
        self.assertIn("読み取り専用", skill.partition("\n---\n")[0])
        for destination in ("workspace-bootstrap", "project-protection"):
            self.assertIn(f"(../{destination}/SKILL.md)", skill)

    def test_workspace_bootstrap_preserves_and_deduplicates_instructions(self) -> None:
        skill = self.read("plugins/happy-coding/skills/workspace-bootstrap/SKILL.md")

        for expected in (
            "`.github/copilot-instructions.md`",
            "`.github/instructions/*.instructions.md`",
            "overrideが有効なら隠れるAGENTSを新設提案しない",
            "override廃止",
            "通常AGENTS移行",
            "fallbackが有効なら新AGENTSのshadow影響",
            "fallback制約を保つ統合差分",
            "fallback移行は別変更として明示承認を得る",
            "`applyTo`の範囲をrootへ一般化せず",
            "最寄りAGENTSまたはscope明示指示で保つ",
            "`AGENTS.fragment.md`",
            "有効な既存指示の構造・管理内容を保ち、全文置換しない",
            "Copilot指示は全文複製せず",
            "重複させず",
            "矛盾は優先順位・scopeを確認して解消する",
        ):
            with self.subTest(expected=expected):
                self.assertIn(expected, skill)

    def test_review_rules_are_optional_and_limited_to_high_impact_constraints(self) -> None:
        skill = self.read("plugins/happy-coding/skills/workspace-bootstrap/SKILL.md")
        template = self.read("plugins/happy-coding/skills/workspace-bootstrap/assets/AGENTS.md")

        for expected in (
            "## Code Review Rules",
            "採用済みAcceptance Criteria",
            "外部contract",
            "安全invariant",
            "重大誤動作",
            "data損失",
            "誤正常終了",
            "実装・CI・事故記録は必要性とscopeの証拠",
            "一時workaround・検討過程・非採用挙動を恒久化しない",
            "一般lint／style／test推奨は入れない",
        ):
            with self.subTest(expected=expected):
                self.assertIn(expected, skill if expected != "## Code Review Rules" else template)
        self.assertIn("該当がなければsectionごと省く", template)
        self.assertIn("権限／security境界の破れ", template)


if __name__ == "__main__":
    unittest.main()
