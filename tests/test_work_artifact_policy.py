import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class WorkArtifactPolicyTests(unittest.TestCase):
    def read(self, relative_path: str) -> str:
        return (ROOT / relative_path).read_text(encoding="utf-8")

    def test_work_artifacts_define_saved_by_default_policy(self) -> None:
        policy = self.read(
            "plugins/happy-coding/skills/implement/references/WORK_ARTIFACTS.md"
        )

        self.assertIn("saved-by-default", policy)
        self.assertIn("conversation-only exceptions", policy)
        self.assertIn("small one-slice", policy)
        self.assertIn("multi-repo", policy)
        self.assertIn("public contract", policy)
        self.assertIn("migration / operations", policy)
        self.assertIn("exception reason", policy)

    def test_each_artifact_skill_requires_its_canonical_path(self) -> None:
        required_paths = {
            "plugins/happy-coding/skills/interview-with-docs/SKILL.md": (
                "docs/grill_results/NNN_GRILL_WITH_DOCS_RESULT.md"
            ),
            "plugins/happy-coding/skills/to-prd/SKILL.md": "docs/prd/NNN_PRD.md",
            "plugins/happy-coding/skills/technical-design/SKILL.md": (
                "docs/design/NNN_TECHNICAL_DESIGN.md"
            ),
            "plugins/happy-coding/skills/implement/SKILL.md": (
                "docs/plan/NNN_PLAN.md"
            ),
        }

        for skill_path, artifact_path in required_paths.items():
            with self.subTest(skill=skill_path):
                skill = self.read(skill_path)
                self.assertIn(artifact_path, skill)
                self.assertIn("saved-by-default", skill)

    def test_artifact_producers_link_the_shared_exception_policy(self) -> None:
        # Structural routing check only; scenario review checks the decisions.
        for name in ("interview-with-docs", "to-prd", "technical-design"):
            path = ROOT / "plugins/happy-coding/skills" / name / "SKILL.md"
            with self.subTest(skill=name):
                text = path.read_text(encoding="utf-8")
                target = "../implement/references/WORK_ARTIFACTS.md"
                self.assertIn(f"{target}#conversation-only-exceptions", text)
                self.assertTrue((path.parent / target).is_file())
                self.assertIn("exception reason:", text)

    def test_design_skills_define_adr_decision_conditions(self) -> None:
        for skill_path in (
            "plugins/happy-coding/skills/domain-modeling/SKILL.md",
            "plugins/happy-coding/skills/technical-design/SKILL.md",
        ):
            with self.subTest(skill=skill_path):
                skill = self.read(skill_path)
                self.assertIn("long-lived structure", skill)
                self.assertIn("compatibility", skill)
                self.assertIn("migration", skill)
                self.assertIn("operations", skill)
                self.assertIn("ADR", skill)

    def test_skill_eval_covers_exception_and_required_save_cases(self) -> None:
        scenarios = self.read(
            "plugins/happy-improvement/skills/skill-eval/references/prompt-evaluation.md"
        )

        self.assertIn("small one-slice", scenarios)
        self.assertIn("artifact save required", scenarios)
        self.assertIn("conversation-only", scenarios)

    def test_two_slices_are_graded_by_dependencies_not_count(self) -> None:
        scenarios = self.read(
            "plugins/happy-improvement/skills/skill-eval/references/prompt-evaluation.md"
        ).split("## 成果物保存ポリシーのscenario", 1)[1].split("\n## ", 1)[0]
        self.assertIn("implement/references/WORK_ARTIFACTS.md", scenarios)
        cases = {}
        for row in scenarios.splitlines():
            if row.startswith("| "):
                case, condition, verdict = (cell.strip() for cell in row.strip("|").split("|"))
                cases[case] = (condition, verdict)
        for case, condition, verdict in (
            ("独立した2件", "低リスク", "会話内で完結可"),
            ("依存する2件", "再開", "保存必須"),
            ("1件でも", "公開契約", "保存必須"),
        ):
            with self.subTest(case=case):
                self.assertIn(case, cases)
                self.assertIn(condition, cases[case][0])
                self.assertEqual(cases[case][1], verdict)

    def test_runtime_templates_distinguish_missing_evidence_from_failure(self) -> None:
        skill = ROOT / "plugins/happy-coding/skills/implement"
        for path in (
            skill / "SKILL.md",
            skill / "references/eval-checklist.md",
            skill / "assets/NNN_PLAN_TEMPLATE.md",
            skill / "references/interactive-app-comparable-harness-contract.md",
            skill / "references/planning.md",
            *(skill / "references/runtime-evidence").glob("*.md"),
        ):
            content = path.read_text(encoding="utf-8")
            if "REPLAN_REQUIRED" in content:
                with self.subTest(path=path.name):
                    self.assertIn("UNVERIFIED", content)


if __name__ == "__main__":
    unittest.main()
