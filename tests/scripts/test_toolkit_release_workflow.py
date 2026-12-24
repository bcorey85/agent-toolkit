"""Run the toolkit-release workflow's inline script against a stub `gh` serving a temp git repo."""

import json
import os
import pathlib
import subprocess
import tempfile
import unittest

from isolated_state import GIT_ENV
from release_gh_stub import ReleaseGhStub


class ToolkitReleaseWorkflowTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = pathlib.Path(folder.name)
        self.repo = self.folder / "repo"
        self.repo.mkdir()
        self.git("init", "-q", "-b", "master")
        self.write_note("2026-01-01-base.md", "fixed", "Base title")
        self.base_rev = self.commit("base")
        self.tags = {"v1.2.3": {"rev": self.base_rev, "release": True}}

    def git(self, *arguments):
        environment = {**os.environ, **GIT_ENV}
        result = subprocess.run(
            ["git", "-C", str(self.repo), *arguments], env=environment, capture_output=True, text=True, check=True
        )
        return result.stdout.strip()

    def commit(self, message):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)
        return self.git("rev-parse", "HEAD")

    def write_note(self, name, change_type, title, breaking=False, kind="fix"):
        notes = self.repo / "docs" / "changes" / "notes"
        notes.mkdir(parents=True, exist_ok=True)
        lines = ["---", f"change_type: {json.dumps(change_type)}", f"title: {json.dumps(title)}"]
        if kind is not None:
            lines.append(f"kind: {json.dumps(kind)}")
        if breaking:
            lines.append("breaking: true")
        lines.extend(["---", "", 'title: "decoy"'])
        (notes / name).write_text("\n".join(lines) + "\n")

    def release(self, bump):
        tip = self.commit("tip")
        stub = ReleaseGhStub(self.folder / "stub", self.repo, tip, self.tags)
        return tip, stub.run(bump)

    def posts(self, result):
        return [write for write in result.writes if write["kind"] == "post_ref"]

    def creates(self, result):
        return [write for write in result.writes if write["kind"] == "release_create"]

    def test_auto_level_and_grouped_notes(self):
        self.write_note("2026-02-01-fixed.md", "fixed", "Fix a thing")
        self.write_note("2026-02-03-removed.md", "removed", "Remove a thing")
        tip, result = self.release("auto")
        self.assertEqual(result.returncode, 0, result.output)
        self.assertEqual(self.posts(result), [{"kind": "post_ref", "ref": "refs/tags/v1.3.0", "sha": tip}])
        [create] = self.creates(result)
        self.assertEqual(create["tag"], "v1.3.0")
        self.assertIn("-F", create["args"])
        self.assertNotIn("--generate-notes", create["args"])
        expected_body = "Level: minor\n\n### Removed\n\n- Remove a thing\n\n### Fixed\n\n- Fix a thing\n"
        self.assertEqual(create["body"], expected_body)

    def test_base_list_longer_than_one_argument_is_released(self):
        linux_argument_limit = 128 * 1024
        names = [f"2026-01-02-{number:04}-{'x' * 200}.md" for number in range(700)]
        self.assertGreater(len(json.dumps(names)), linux_argument_limit)
        for name in names:
            self.write_note(name, "added", "Already released")
        self.tags["v1.2.3"]["rev"] = self.commit("many notes")

        self.write_note("2026-02-01-fixed.md", "fixed", "Fix a thing")
        tip, result = self.release("auto")
        self.assertEqual(result.returncode, 0, result.output)
        self.assertEqual(self.posts(result), [{"kind": "post_ref", "ref": "refs/tags/v1.2.4", "sha": tip}])
        [create] = self.creates(result)
        self.assertEqual(create["body"], "Level: patch\n\n### Fixed\n\n- Fix a thing\n")

    def test_breaking_change_file_gives_major(self):
        self.write_note("2026-02-01-removed.md", "removed", "Remove a skill", breaking=True)
        self.write_note("2026-02-02-fixed.md", "fixed", "Fix a thing")
        tip, result = self.release("auto")
        self.assertEqual(result.returncode, 0, result.output)
        self.assertEqual(self.posts(result), [{"kind": "post_ref", "ref": "refs/tags/v2.0.0", "sha": tip}])
        [create] = self.creates(result)
        self.assertTrue(create["body"].startswith("Level: major\n"))
        self.assertIn("- Remove a skill (breaking)\n", create["body"])

    def test_lower_override_is_refused_naming_the_computed_level(self):
        self.write_note("2026-02-01-changed.md", "changed", "Change a thing")
        _, result = self.release("patch")
        self.assertEqual(result.returncode, 1)
        self.assertIn("minor", result.output)
        self.assertEqual(result.writes, [])

    def test_no_new_change_files_refuses(self):
        (self.repo / "README.md").write_text("readme\n")
        base_note = self.repo / "docs" / "changes" / "notes" / "2026-01-01-base.md"
        base_note.write_text(base_note.read_text() + "edited\n")
        _, result = self.release("auto")
        self.assertEqual(result.returncode, 1)
        self.assertIn("v1.2.3", result.output)
        self.assertEqual(result.writes, [])

    def test_retry_builds_notes_from_the_previous_tag(self):
        self.write_note("2026-02-01-changed.md", "changed", "Change a thing")
        tip = self.commit("tip")
        self.tags["v1.3.0"] = {"rev": tip, "release": False}
        stub = ReleaseGhStub(self.folder / "stub", self.repo, tip, self.tags)
        result = stub.run("patch")
        self.assertEqual(result.returncode, 0, result.output)
        self.assertEqual(self.posts(result), [])
        [create] = self.creates(result)
        self.assertEqual(create["tag"], "v1.3.0")
        self.assertTrue(create["body"].startswith("Level: minor\n"))
        self.assertIn("Change a thing", create["body"])

    def test_fixed_and_security_only_give_patch(self):
        self.write_note("2026-02-02-fixed.md", "fixed", "Fix a thing")
        self.write_note("2026-02-01-security.md", "security", "Close a hole")
        tip, result = self.release("auto")
        self.assertEqual(result.returncode, 0, result.output)
        self.assertEqual(self.posts(result), [{"kind": "post_ref", "ref": "refs/tags/v1.2.4", "sha": tip}])
        [create] = self.creates(result)
        self.assertTrue(create["body"].startswith("Level: patch\n"))
        self.assertLess(create["body"].index("### Fixed"), create["body"].index("### Security"))

    def test_unparseable_note_stops_before_the_tag(self):
        self.write_note("2026-02-01-good.md", "fixed", "Fix a thing")
        self.write_note("2026-02-02-bad.md", "bogus", "Bad note")
        _, result = self.release("auto")
        self.assertEqual(result.returncode, 1)
        self.assertIn("2026-02-02-bad.md", result.output)
        self.assertEqual(result.writes, [])

    def test_higher_override_raises_the_level(self):
        self.write_note("2026-02-01-fixed.md", "fixed", "Fix a thing")
        tip, result = self.release("major")
        self.assertEqual(result.returncode, 0, result.output)
        self.assertEqual(self.posts(result), [{"kind": "post_ref", "ref": "refs/tags/v2.0.0", "sha": tip}])
        [create] = self.creates(result)
        self.assertTrue(create["body"].startswith("Level: major\n"))

    def test_non_patch_kind_forces_minor_and_refuses_patch(self):
        self.write_note("2026-02-01-structured.md", "fixed", "Structured fix", kind="structured")
        tip, auto_result = self.release("auto")
        self.assertEqual(auto_result.returncode, 0, auto_result.output)
        self.assertEqual(self.posts(auto_result), [{"kind": "post_ref", "ref": "refs/tags/v1.3.0", "sha": tip}])
        [create] = self.creates(auto_result)
        self.assertTrue(create["body"].startswith("Level: minor\n"))

        stub = ReleaseGhStub(self.folder / "stub-patch", self.repo, tip, self.tags)
        patch_result = stub.run("patch")
        self.assertEqual(patch_result.returncode, 1)
        self.assertIn("minor", patch_result.output)
        self.assertIn("2026-02-01-structured.md", patch_result.output)
        self.assertEqual(patch_result.writes, [])

    def test_procedure_rule_fixed_allows_patch(self):
        self.write_note("2026-02-01-proc.md", "fixed", "Clarify procedure", kind="procedure-rule")
        tip, result = self.release("auto")
        self.assertEqual(result.returncode, 0, result.output)
        self.assertEqual(self.posts(result), [{"kind": "post_ref", "ref": "refs/tags/v1.2.4", "sha": tip}])
        [create] = self.creates(result)
        self.assertTrue(create["body"].startswith("Level: patch\n"))

    def test_missing_kind_stops_before_the_tag(self):
        self.write_note("2026-02-01-nokind.md", "fixed", "Missing kind", kind=None)
        _, result = self.release("auto")
        self.assertEqual(result.returncode, 1)
        self.assertIn("2026-02-01-nokind.md", result.output)
        self.assertEqual(result.writes, [])


if __name__ == "__main__":
    unittest.main()
