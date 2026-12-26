import re
import unittest
from pathlib import Path

from tests.skill_markdown import link_targets, read_markdown

ROOT = Path(__file__).resolve().parents[1]


class WorkArtifactPolicyTests(unittest.TestCase):
    def read(self, relative_path: str) -> str:
        return read_markdown(ROOT / relative_path)

    def test_work_artifacts_define_saved_by_default_policy(self) -> None:
        policy = self.read(
            "plugins/happy-coding/skills/implement/references/WORK_ARTIFACTS.md"
        )

        self.assertIn("saved-by-default", policy)
        self.assertRegex(policy, r"small one-slice|小さく低リスクの変更")
        conditions = (
            "multi-repo", "public contract", "long-lived structure", "compatibility", "migration", "operations",
        )
        self.assertTrue(
            any(
                all(item in sentence for item in conditions)
                and sentence.strip().endswith(("例外を選べません", "例外を認めません", "保存が必須です"))
                for sentence in policy.split("。")
            ),
            "The mandatory save conditions must exclude the conversation-only exception.",
        )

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
        # Verify that each producer reaches the shared handoff format.
        skills = "plugins/happy-coding/skills"
        policy = self.read(f"{skills}/implement/references/WORK_ARTIFACTS.md")
        heading = re.search(
            r"^ {0,3}(#{1,6})[ \t]+conversation-only exceptions(?:[ \t]+#+)?[ \t]*$",
            policy,
            re.MULTILINE | re.IGNORECASE,
        )
        if not heading:
            self.fail("Missing conversation-only exceptions section")
        depth = len(heading[1])
        body = policy[heading.end():]
        exceptions = re.split(rf"^ {{0,3}}#{{1,{depth}}}[ \t]", body, maxsplit=1, flags=re.MULTILINE)[0]
        self.assertIn("artifacts: conversation-only", exceptions)
        self.assertIn("exception reason:", exceptions)

        producers = ("interview-with-docs", "to-prd", "domain-modeling", "technical-design", "implement")
        for name in producers:
            with self.subTest(skill=name):
                text = self.read(f"{skills}/{name}/SKILL.md")
                prefix = "" if name == "implement" else "../implement/"
                target = f"{prefix}references/WORK_ARTIFACTS.md#conversation-only-exceptions"
                self.assertIn(target, link_targets(text))

    def test_design_skills_define_adr_decision_conditions(self) -> None:
        for skill_path in (
            "plugins/happy-coding/skills/domain-modeling/SKILL.md",
            "plugins/happy-coding/skills/technical-design/SKILL.md",
        ):
            with self.subTest(skill=skill_path):
                skill = self.read(skill_path)
                topics = (
                    "ADR", "互換性|compatibility", "long-lived structure|長期的な(?:技術)?構造",
                    "migration|移行", "operations|運用",
                )
                self.assertTrue(
                    any(all(re.search(topic, p) for topic in topics) for p in skill.split("\n\n")),
                    "No ADR guidance covering structure, compatibility, migration and operations",
                )

    def test_skill_eval_covers_exception_and_required_save_cases(self) -> None:
        scenarios = self.read(
            "plugins/happy-improvement/skills/skill-eval/references/prompt-evaluation.md"
        )

        edge = next((line for line in scenarios.splitlines() if "small one-slice" in line), "")
        self.assertIn("artifacts: conversation-only", edge)
        self.assertRegex(edge, r"低リスク|リスクが低い")
        required = next((line for line in scenarios.splitlines() if "artifact save required" in line), "")
        self.assertRegex(required, r"公開契約|public contract")
        self.assertIn("保存", required)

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
