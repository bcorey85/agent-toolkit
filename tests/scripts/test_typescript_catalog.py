"""The smell-reviewer's helper catalog on a TypeScript tree, through `refactor_flow.py branch-prep`."""

import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

import row_files
import toolkit_paths

sys.path.insert(0, str(toolkit_paths.LIB_DIR))
import tree_sitter_xml

SCRIPT = pathlib.Path(
    os.environ.get("REFACTOR_FLOW_PATH")
    or toolkit_paths.CLAUDE_DIR / "skills" / "refactor" / "scripts" / "refactor_flow.py"
)
GIT_ENV = {
    "GIT_AUTHOR_NAME": "t",
    "GIT_AUTHOR_EMAIL": "t@example.com",
    "GIT_COMMITTER_NAME": "t",
    "GIT_COMMITTER_EMAIL": "t@example.com",
    "GIT_CONFIG_GLOBAL": "/dev/null",
    "GIT_CONFIG_SYSTEM": "/dev/null",
}
HELPER_TS = (
    "export const SEPARATOR = `${'a'}\0${'b'}`;\n\n"
    "export function findByKey(items: Item[], wanted: string): Item | undefined {\n"
    "  if (!items) {\n    return undefined;\n  }\n"
    "  for (const item of items) {\n    if (item.id === wanted) {\n      return item;\n    }\n  }\n"
    "  return undefined;\n}\n"
)
ADDED_TS = (
    "export function getNodeFromPlan(planNodes: PlanNode[], nodeId: string): PlanNode | undefined {\n"
    "  const nodes = planNodes;\n  if (!nodes) {\n    return undefined;\n  }\n"
    "  for (const node of nodes) {\n    if (node.key === nodeId) {\n      return node;\n    }\n  }\n"
    "  return undefined;\n}\n"
)


@unittest.skipUnless(
    tree_sitter_xml.tree_sitter_command() and (tree_sitter_xml.parser_dir() / "typescript.so").is_file(),
    "tree-sitter CLI or the typescript grammar is not installed",
)
class TypescriptCatalogTest(unittest.TestCase):
    def setUp(self):
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        self.temp_root = pathlib.Path(temp_dir.name)
        self.home = self.temp_root / "home"
        (self.home / ".claude").mkdir(parents=True)
        self.repo = self.temp_root / "repo"
        self.repo.mkdir()

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.repo, env={**os.environ, **GIT_ENV}, check=True, capture_output=True)

    def commit(self, rel, body, message):
        path = self.repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body)
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)

    def test_branch_prep_catalogs_typescript_helpers_when_a_source_holds_a_nul_byte(self):
        # A NUL in a source file reaches tree-sitter's XML verbatim; the file sorts last, so its syntax error
        # summary line also follows the XML.
        self.git("init", "-q", "-b", "main")
        self.commit("zz/find.ts", HELPER_TS, "helper")
        self.git("checkout", "-q", "-b", "feature")
        self.commit("plan/nodes.ts", ADDED_TS, "work")
        env = {
            **os.environ,
            **GIT_ENV,
            **row_files.install(self.temp_root),
            "HOME": str(self.home),
            "REFACTOR_JSCPD_CMD": "/nonexistent-jscpd",
            tree_sitter_xml.PARSER_DIR_ENV: str(tree_sitter_xml.parser_dir()),
        }

        done = subprocess.run(
            [sys.executable, str(SCRIPT), "branch-prep"], cwd=self.repo, env=env, capture_output=True, text=True
        )

        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertNotIn("Incomplete helper search", done.stdout)
        self.assertIn("    - zz/find.ts:3-13 findByKey(items: Item[], wanted: string)", done.stdout)


if __name__ == "__main__":
    unittest.main()
