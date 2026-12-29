import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class WorkspaceBootstrapReviewRulesTests(unittest.TestCase):
    def read(self, relative_path: str) -> str:
        return (ROOT / relative_path).read_text(encoding="utf-8")

    def test_windows_naming_route_is_optional_and_resolves_to_store_skill(self) -> None:
        bootstrap = ROOT / "plugins/happy-coding/skills/workspace-bootstrap"
        route = "../microsoft-store-readiness/assets/AGENTS.fragment.md"
        body = (bootstrap / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn(f"({route})", body)
        # Guard the declared scope. Actual routing is checked in separate Codex sessions.
        rule = next(line for line in body.splitlines() if route in line)
        self.assertIn("デスクトップアプリ", rule)
        self.assertRegex(rule, r"CI が Windows[^。]*だけでは加えない")
        self.assertIn("対象アプリの配下に限定", body)
        fragment = (bootstrap / route).read_text(encoding="utf-8")
        target = (bootstrap / route).parent.parent
        self.assertIn(f"name: {target.name}\n", (target / "SKILL.md").read_text(encoding="utf-8"))
        self.assertIn(f"`{target.name}`", fragment)
        for condition in ("Windows", "商標", "専用拡張子", "案出し", "対象外"):
            self.assertIn(condition, fragment)
        template = (bootstrap / "assets/AGENTS.md").read_text(encoding="utf-8")
        self.assertNotIn(target.name, template)

    def test_instruction_precedence_and_onboarding_routes(self) -> None:
        # Check declared precedence and destinations. A static test cannot prove read-only behavior.
        for name in ("repo-onboarding", "workspace-bootstrap"):
            with self.subTest(skill=name):
                body = self.read(f"plugins/happy-coding/skills/{name}/SKILL.md")
                paragraph = next(p for p in body.split("\n\n") if "project_doc_fallback_filenames" in p)
                self.assertLess(paragraph.index("AGENTS.override.md"), paragraph.index("AGENTS.md"))
                self.assertLess(paragraph.index("AGENTS.md"), paragraph.index("project_doc_fallback_filenames"))

        skill = self.read("plugins/happy-coding/skills/repo-onboarding/SKILL.md")
        self.assertRegex(skill.partition("\n---\n")[0], r"読み取り専用|読取専用|read-only")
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
            "矛盾は優先順位・scopeを確認して解消する",
        ):
            with self.subTest(expected=expected):
                self.assertIn(expected, skill)

        # Check the scope of the extraction, not just the presence of "Copilot".
        self.assertRegex(
            skill,
            r"Copilot指示は全文(?:を)?(?:複製|コピー)せず[^。\n]*"
            r"高重要度ルール(?:のみ|だけ)(?:を)?抽出する(?:。|$)",
        )
        self.assertRegex(skill, r"同義(?:の指示)?を重複させず|同義の重複を避け")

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
        ):
            with self.subTest(expected=expected):
                self.assertIn(expected, skill if expected != "## Code Review Rules" else template)
        self.assertRegex(skill, r"一般lint／style／test推奨は(?:入れない|含めない)(?:。|$)")
        self.assertRegex(template, r"該当がなければ(?:section|セクション)ごと省く")
        self.assertIn("権限／security境界の破れ", template)


if __name__ == "__main__":
    unittest.main()
