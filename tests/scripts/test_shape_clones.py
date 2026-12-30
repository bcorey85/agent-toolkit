"""Tests for shape_clones: renamed copies and near matches, on Python, TypeScript, Rust and SQL bodies."""

import importlib.util
import os
import stat
import subprocess
import sys
import tempfile
import textwrap
import unittest
from collections import namedtuple
from pathlib import Path
from unittest import mock

import toolkit_paths

SHAPE_CLONES = toolkit_paths.CLAUDE_DIR / "skills" / "refactor" / "scripts" / "shape_clones.py"
module_spec = importlib.util.spec_from_file_location("shape_clones", SHAPE_CLONES)
shape_clones = importlib.util.module_from_spec(module_spec)
module_spec.loader.exec_module(shape_clones)
sys.path.insert(0, str(SHAPE_CLONES.parent))
import tree_sitter_xml  # noqa: E402

Untracked = namedtuple("Untracked", ["path", "added_lines"])
DiffFile = namedtuple("DiffFile", ["path", "hunks"])
DiffHunk = namedtuple("DiffHunk", ["added"])
ShapesRead = namedtuple("ShapesRead", ["pairs", "notes"])


def typescript_available():
    command = tree_sitter_xml.tree_sitter_command()
    grammars = [tree_sitter_xml.parser_dir() / f"{name}.so" for name in ("typescript", "tsx")]
    return bool(command) and all(grammar.is_file() for grammar in grammars)


FIND_BY_KEY_PY = """\
def find_by_key(items, wanted):
    if not items:
        return None
    for item in items:
        if item.id == wanted:
            return item
    return None
"""

RENAMED_COPY_PY = """\
def get_node_from_plan(plan_nodes, node_id):
    if not plan_nodes:
        return None
    for node in plan_nodes:
        if node.key == node_id:
            return node
    return None
"""

# The same lookup with a lookup step and a guard on the plan: close, but not a copy.
DOMAIN_NAMED_PY = """\
def get_node_from_plan(plan, node_id):
    if plan is None:
        return None
    nodes = plan.nodes
    for node in nodes:
        if node.id == node_id:
            return node
    return None
"""

COUNT_UNDER_PY = """\
def count_under(values, limit):
    total = 0
    for value in values:
        if value < limit:
            total += 1
    return total
"""

COUNT_UP_TO_PY = COUNT_UNDER_PY.replace("count_under", "tally_up_to").replace("value < limit", "value <= limit")

FIND_BY_KEY_TS = """\
export function findByKey(items: Item[], wanted: string): Item | undefined {
  if (!items) {
    return undefined;
  }
  for (const item of items) {
    if (item.id === wanted) {
      return item;
    }
  }
  return undefined;
}
"""

RENAMED_COPY_TS = """\
export function getNodeFromPlan(planNodes: PlanNode[], nodeId: string): PlanNode | undefined {
  if (!planNodes) {
    return undefined;
  }
  for (const node of planNodes) {
    if (node.key === nodeId) {
      return node;
    }
  }
  return undefined;
}
"""

COUNT_UNDER_TS = """\
export function countUnder(values: number[], limit: number): number {
  let total = 0;
  for (const value of values) {
    if (value < limit) {
      total += 1;
    }
  }
  return total;
}
"""

COUNT_UP_TO_TS = COUNT_UNDER_TS.replace("countUnder", "tallyUpTo").replace("value < limit", "value <= limit")


class ShapeRepoTestCase(unittest.TestCase):
    def setUp(self):
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        self.root = Path(temp_dir.name)
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)

    def write(self, name, text):
        target = self.root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)

    def shapes(self, *changed_names):
        """The ShapesRead when each named file is the branch's work: every line of it counts as added."""
        untracked = []
        for name in changed_names:
            lines = (self.root / name).read_text().splitlines()
            untracked.append(Untracked(name, list(enumerate(lines, start=1))))
        return self.shapes_of([], untracked)

    def shapes_of(self, diff_files, untracked):
        change = shape_clones.read_change(diff_files, untracked, self.root)
        return ShapesRead(shape_clones.find_pairs(change.changed, change.functions), change.notes)

    def pair_names(self, result):
        return [(pair.changed.name, pair.other.name, pair.distance) for pair in result.pairs]


class PythonShapeTest(ShapeRepoTestCase):
    def test_a_copy_with_renamed_names_and_attributes_is_a_renamed_copy_pair(self):
        self.write("lib/finders.py", FIND_BY_KEY_PY)
        self.write("plan/nodes.py", RENAMED_COPY_PY)

        result = self.shapes("plan/nodes.py")

        self.assertEqual([("get_node_from_plan", "find_by_key", 0)], self.pair_names(result))

    def test_a_one_token_variant_is_a_near_match_pair(self):
        self.write("lib/counts.py", COUNT_UNDER_PY)
        self.write("plan/tally.py", COUNT_UP_TO_PY)

        result = self.shapes("plan/tally.py")

        self.assertEqual([("tally_up_to", "count_under", 1)], self.pair_names(result))

    def test_a_statement_moved_out_of_an_if_is_not_a_renamed_copy(self):
        inside = (
            "def f(x, y, z):\n    if x:\n        a(y)\n        b(z)\n    c = [x, y, z]\n"
            "    return c, x, y, z, x, y, z\n"
        )
        outside = (
            "def g(x, y, z):\n    if x:\n        a(y)\n    b(z)\n    c = [x, y, z]\n    return c, x, y, z, x, y, z\n"
        )
        self.write("lib/inside.py", inside)
        self.write("lib/outside.py", outside)

        result = self.shapes("lib/outside.py")

        self.assertNotIn(0, [pair.distance for pair in result.pairs])

    def test_an_argument_moved_out_of_a_nested_call_is_not_a_renamed_copy(self):
        nested_in = (
            "def f(a, b, c):\n    r = k(g(a, b), c)\n    s = [a, b, c]\n    t = (a, b, c)\n"
            "    return r, s, t, a, b, c, r\n"
        )
        nested_out = (
            "def h(a, b, c):\n    r = k(g(a), b, c)\n    s = [a, b, c]\n    t = (a, b, c)\n"
            "    return r, s, t, a, b, c, r\n"
        )
        self.write("lib/in.py", nested_in)
        self.write("lib/out.py", nested_out)

        result = self.shapes("lib/out.py")

        self.assertNotIn(0, [pair.distance for pair in result.pairs])

    def test_a_body_two_tokens_apart_is_no_pair(self):
        self.write("lib/counts.py", COUNT_UNDER_PY)
        self.write("plan/tally.py", COUNT_UP_TO_PY.replace("total += 1", "total -= 2"))

        self.assertEqual([], self.shapes("plan/tally.py").pairs)

    def test_a_function_the_branch_did_not_touch_is_not_a_changed_side(self):
        self.write("lib/finders.py", FIND_BY_KEY_PY)
        self.write("plan/nodes.py", RENAMED_COPY_PY)
        self.write("other.py", "x = 1\n")

        self.assertEqual([], self.shapes("other.py").pairs)

    def test_a_body_under_the_token_floor_is_never_compared(self):
        self.write("lib/a.py", "def one(x):\n    return x.y\n")
        self.write("lib/b.py", "def two(a):\n    return a.b\n")

        self.assertEqual([], self.shapes("lib/b.py").pairs)

    def test_two_test_files_pair_with_nothing(self):
        self.write("tests/test_a.py", FIND_BY_KEY_PY)
        self.write("tests/test_b.py", RENAMED_COPY_PY)

        self.assertEqual([], self.shapes("tests/test_b.py").pairs)

    def test_a_file_that_is_not_python_is_counted_in_a_note_and_the_rest_still_compares(self):
        self.write("broken.py", "def (:\n")
        self.write("lib/finders.py", FIND_BY_KEY_PY)
        self.write("plan/nodes.py", RENAMED_COPY_PY)

        result = self.shapes("plan/nodes.py")

        self.assertEqual(1, len(result.pairs))
        self.assertEqual(1, len(result.notes))
        self.assertIn("1 Python file(s) not read", result.notes[0])
        self.assertIn("broken.py", result.notes[0])

    def test_a_tracked_file_deleted_from_the_work_tree_is_no_note_and_the_rest_still_compares(self):
        self.write("gone.py", FIND_BY_KEY_PY)
        self.write("lib/finders.py", FIND_BY_KEY_PY)
        self.write("plan/nodes.py", RENAMED_COPY_PY)
        subprocess.run(["git", "add", "gone.py"], cwd=self.root, check=True)
        (self.root / "gone.py").unlink()

        result = self.shapes("plan/nodes.py")

        self.assertEqual([], result.notes)
        self.assertEqual([("get_node_from_plan", "find_by_key", 0)], self.pair_names(result))

    def test_a_docstring_and_annotations_do_not_change_the_body_tokens(self):
        plain = shape_clones.python_functions("a.py", FIND_BY_KEY_PY.encode())[0]
        annotated_source = FIND_BY_KEY_PY.replace(
            "def find_by_key(items, wanted):",
            'def find_by_key(items: list, wanted: int) -> int:\n    """Find the item."""',
        )
        annotated = shape_clones.python_functions("a.py", annotated_source.encode())[0]

        self.assertEqual(plain.tokens, annotated.tokens)

    def test_a_function_the_branch_only_edited_pairs_but_does_not_count_as_added(self):
        self.write("lib/finders.py", FIND_BY_KEY_PY)
        self.write("plan/nodes.py", RENAMED_COPY_PY)
        edited_line = DiffFile("plan/nodes.py", [DiffHunk([(3, RENAMED_COPY_PY.splitlines()[2])])])

        result = self.shapes_of([edited_line], [])

        self.assertEqual([("get_node_from_plan", "find_by_key", 0)], self.pair_names(result))
        self.assertEqual([], shape_clones.read_change([edited_line], [], self.root).added)

    def test_a_function_outside_the_changed_lines_of_its_file_is_not_a_changed_side(self):
        self.write("lib/finders.py", FIND_BY_KEY_PY)
        self.write("lib/counts.py", COUNT_UNDER_PY)
        self.write("plan/both.py", RENAMED_COPY_PY + "\n" + COUNT_UP_TO_PY)
        first_function_lines = [(number, "") for number in range(1, 8)]

        result = self.shapes_of([DiffFile("plan/both.py", [DiffHunk(first_function_lines)])], [])

        self.assertEqual([("get_node_from_plan", "find_by_key", 0)], self.pair_names(result))

    def test_an_async_function_pairs_with_a_renamed_copy(self):
        self.write("lib/finders.py", FIND_BY_KEY_PY)
        self.write("plan/nodes.py", RENAMED_COPY_PY.replace("def get_node_from_plan", "async def get_node_later"))

        self.assertEqual([("get_node_later", "find_by_key", 0)], self.pair_names(self.shapes("plan/nodes.py")))

    def test_a_class_method_pairs_with_a_renamed_copy(self):
        self.write("lib/finders.py", FIND_BY_KEY_PY)
        self.write("plan/nodes.py", "class Plan:\n" + textwrap.indent(RENAMED_COPY_PY, "    "))

        self.assertEqual([("get_node_from_plan", "find_by_key", 0)], self.pair_names(self.shapes("plan/nodes.py")))

    def test_a_function_with_only_its_def_line_changed_does_not_count_as_added(self):
        self.write("lib/finders.py", FIND_BY_KEY_PY)
        self.write("plan/nodes.py", DOMAIN_NAMED_PY)
        def_line = DOMAIN_NAMED_PY.splitlines()[0]
        edited_signature = DiffFile("plan/nodes.py", [DiffHunk([(1, def_line)])])

        self.assertEqual([], shape_clones.read_change([edited_signature], [], self.root).added)

    def test_nested_and_overlapping_functions_never_pair_with_each_other(self):
        tokens = ("a",) * shape_clones.MIN_BODY_TOKENS
        outer = shape_clones.FunctionShape("a.py", "outer", 1, 20, tokens)
        inner = shape_clones.FunctionShape("a.py", "inner", 5, 10, tokens)
        apart = shape_clones.FunctionShape("a.py", "apart", 30, 40, tokens)

        nested_pairs = shape_clones.find_pairs([outer], [outer, inner])
        apart_pairs = shape_clones.find_pairs([outer], [outer, inner, apart])

        self.assertEqual([], nested_pairs)
        self.assertEqual(["apart"], [pair.other.name for pair in apart_pairs])


@unittest.skipUnless(typescript_available(), "tree-sitter CLI or the typescript/tsx grammar is not installed")
class TypeScriptShapeTest(ShapeRepoTestCase):
    def test_a_renamed_copy_with_other_types_is_a_renamed_copy_pair(self):
        self.write("lib/find.ts", FIND_BY_KEY_TS)
        self.write("plan/nodes.ts", RENAMED_COPY_TS)

        result = self.shapes("plan/nodes.ts")

        self.assertEqual([("getNodeFromPlan", "findByKey", 0)], self.pair_names(result))
        self.assertEqual([], result.notes)

    def test_a_one_token_variant_is_a_near_match_pair(self):
        self.write("lib/count.ts", COUNT_UNDER_TS)
        self.write("plan/tally.ts", COUNT_UP_TO_TS)

        self.assertEqual([("tallyUpTo", "countUnder", 1)], self.pair_names(self.shapes("plan/tally.ts")))

    def test_a_tsx_file_compares_with_a_ts_file(self):
        self.write("lib/find.ts", FIND_BY_KEY_TS)
        self.write("ui/Nodes.tsx", RENAMED_COPY_TS)

        self.assertEqual([("getNodeFromPlan", "findByKey", 0)], self.pair_names(self.shapes("ui/Nodes.tsx")))

    def test_a_tracked_typescript_file_deleted_from_the_work_tree_is_no_note(self):
        self.write("gone.ts", FIND_BY_KEY_TS)
        self.write("lib/find.ts", FIND_BY_KEY_TS)
        self.write("plan/nodes.ts", RENAMED_COPY_TS)
        subprocess.run(["git", "add", "gone.ts"], cwd=self.root, check=True)
        (self.root / "gone.ts").unlink()

        result = self.shapes("plan/nodes.ts")

        self.assertEqual([], result.notes)
        self.assertEqual([("getNodeFromPlan", "findByKey", 0)], self.pair_names(result))

    def test_a_cast_type_and_jsx_text_are_placeholders_so_copies_differing_there_still_match(self):
        template = (
            "export function render(items, wanted) {\n  const first = wanted as %s;\n"
            "  for (const item of items) {\n    if (item.id === wanted) { return <div>%s</div>; }\n  }\n"
            "  return null;\n}\n"
        )
        self.write("ui/A.tsx", template % ("Foo", "Hello world"))
        self.write("ui/B.tsx", (template % ("Bar", "Goodbye now")).replace("render", "show"))

        result = self.shapes("ui/B.tsx")

        self.assertEqual([("show", "render", 0)], self.pair_names(result))

    def test_an_arrow_function_takes_the_name_of_its_variable_and_an_anonymous_one_is_left_out(self):
        self.write(
            "lib/arrows.ts",
            "export const pick = (items, wanted) => {\n  for (const item of items) {\n"
            "    if (item.id === wanted) { return item; }\n  }\n  return null;\n};\n"
            "items.map((item) => item.id);\n",
        )

        names = [function.name for function in shape_clones.read_functions(self.root)[0]]

        self.assertEqual(["pick"], names)


TS_PLACEHOLDER_BODY = [
    ("keyword", "for"),
    ("identifier", "item"),
    ("type_identifier", "Foo"),
    ("jsx_text", "Hello"),
    ("property_identifier", "id"),
    ("number", "1"),
    ("true", "true"),
    ("keyword", "return"),
] * 3


def ts_source_xml(root, path, name, params, body):
    """One canned `<source>` as tree-sitter prints it: a function with a name, parameters and leaf body nodes."""
    first_line = f"function {name}({params}) {{"
    start_col = first_line.index("(")
    end_col = first_line.index(")") + 1
    parameter_xml = ", ".join(f"<identifier>{parameter}</identifier>" for parameter in params.split(", "))
    body_xml = "".join(f"<{tag}>{text}</{tag}>" for tag, text in body)
    return (
        f'<source name="{root / path}"><function_declaration srow="0" scol="0" erow="1" ecol="1">function'
        f'<identifier field="name">{name}</identifier>'
        f'<formal_parameters field="parameters" srow="0" scol="{start_col}" erow="0" ecol="{end_col}">'
        f"({parameter_xml})</formal_parameters>{body_xml}</function_declaration></source>"
    )


class StubbedTypeScriptTest(ShapeRepoTestCase):
    """The TypeScript path run against a stub `tree-sitter` that prints canned XML, so it runs without the CLI."""

    def setUp(self):
        super().setUp()
        self.stub_dir = self.root / "stub"
        self.stub_dir.mkdir()
        self.recorded_paths = self.stub_dir / "recorded-paths.txt"
        (self.stub_dir / "typescript.so").write_text("")

    def write_ts(self, path, name, params, body):
        self.write(path, f"function {name}({params}) {{\n}}\n")
        return ts_source_xml(self.root, path, name, params, body)

    def stub_env(self, script_body):
        stub = self.stub_dir / "tree-sitter"
        stub.write_text(f"#!/bin/sh\ncp \"$8\" '{self.recorded_paths}'\n{script_body}\n")
        stub.chmod(stub.stat().st_mode | stat.S_IXUSR)
        return {tree_sitter_xml.TREE_SITTER_ENV: str(stub), tree_sitter_xml.PARSER_DIR_ENV: str(self.stub_dir)}

    def xml_stub_env(self, sources_xml, exit_code=0):
        fixture = self.stub_dir / "fixture.xml"
        fixture.write_text(f'<?xml version="1.0"?><sources>{sources_xml}</sources>')
        return self.stub_env(f"cat '{fixture}'\nexit {exit_code}")

    def shapes_with_env(self, env, *changed_names):
        with mock.patch.dict(os.environ, env):
            return self.shapes(*changed_names)

    def two_copies_xml(self, other_body):
        library = self.write_ts("lib/find.ts", "findByKey", "items, wanted", TS_PLACEHOLDER_BODY)
        plan = self.write_ts("plan/nodes.ts", "getNodeFromPlan", "planNodes, nodeId", other_body)
        return library + plan

    def test_a_renamed_copy_is_a_pair_even_when_tree_sitter_exits_non_zero(self):
        env = self.xml_stub_env(self.two_copies_xml(TS_PLACEHOLDER_BODY), exit_code=1)

        result = self.shapes_with_env(env, "plan/nodes.ts")

        self.assertEqual([("getNodeFromPlan", "findByKey", 0)], self.pair_names(result))
        self.assertEqual([], result.notes)

    def test_cast_type_and_jsx_text_placeholders_hide_the_text_that_differs(self):
        other = [(tag, {"Foo": "Bar", "Hello": "Goodbye now"}.get(text, text)) for tag, text in TS_PLACEHOLDER_BODY]
        env = self.xml_stub_env(self.two_copies_xml(other))

        result = self.shapes_with_env(env, "plan/nodes.ts")

        self.assertEqual([("getNodeFromPlan", "findByKey", 0)], self.pair_names(result))

    def test_copies_differing_only_in_a_boolean_or_null_literal_are_a_renamed_copy_pair(self):
        library_body = [*TS_PLACEHOLDER_BODY, ("null", "null")]
        swaps = {"true": ("false", "false"), "null": ("undefined", "undefined")}
        other = [swaps.get(text, (tag, text)) for tag, text in library_body]
        library = self.write_ts("lib/find.ts", "findByKey", "items, wanted", library_body)
        plan = self.write_ts("plan/nodes.ts", "getNodeFromPlan", "planNodes, nodeId", other)
        env = self.xml_stub_env(library + plan)

        result = self.shapes_with_env(env, "plan/nodes.ts")

        self.assertEqual([("getNodeFromPlan", "findByKey", 0)], self.pair_names(result))

    def test_one_changed_keyword_is_a_near_match_pair(self):
        other = [("keyword", "while") if index == 0 else entry for index, entry in enumerate(TS_PLACEHOLDER_BODY)]
        env = self.xml_stub_env(self.two_copies_xml(other))

        result = self.shapes_with_env(env, "plan/nodes.ts")

        self.assertEqual([("getNodeFromPlan", "findByKey", 1)], self.pair_names(result))

    def test_a_declaration_file_is_never_passed_to_tree_sitter(self):
        library = self.write_ts("lib/find.ts", "findByKey", "items, wanted", TS_PLACEHOLDER_BODY)
        self.write("lib/types.d.ts", "declare function typed(a: number): void;\n")
        env = self.xml_stub_env(library)

        self.shapes_with_env(env, "lib/find.ts")

        recorded = self.recorded_paths.read_text().split()
        self.assertEqual([str(self.root / "lib/find.ts")], recorded)

    def test_a_source_name_that_was_not_asked_for_is_a_note(self):
        self.write_ts("plan/nodes.ts", "getNodeFromPlan", "planNodes, nodeId", TS_PLACEHOLDER_BODY)
        env = self.xml_stub_env('<source name="/elsewhere/other.ts"></source>')

        result = self.shapes_with_env(env, "plan/nodes.ts")

        self.assertEqual(1, len(result.notes))
        self.assertIn("unexpected source name '/elsewhere/other.ts'", result.notes[0])

    def test_xml_with_another_root_is_a_note_naming_the_root(self):
        self.write_ts("plan/nodes.ts", "getNodeFromPlan", "planNodes, nodeId", TS_PLACEHOLDER_BODY)
        env = self.stub_env("echo '<?xml version=\"1.0\"?><other/>'")

        result = self.shapes_with_env(env, "plan/nodes.ts")

        self.assertEqual(1, len(result.notes))
        self.assertIn("root element is <other>", result.notes[0])

    def test_truncated_xml_is_a_note(self):
        self.write_ts("plan/nodes.ts", "getNodeFromPlan", "planNodes, nodeId", TS_PLACEHOLDER_BODY)
        env = self.stub_env('echo \'<?xml version="1.0"?><sources><source name="x">\'')

        result = self.shapes_with_env(env, "plan/nodes.ts")

        self.assertEqual(1, len(result.notes))
        self.assertIn("tree-sitter output did not parse", result.notes[0])

    def test_a_run_that_times_out_is_a_did_not_run_note(self):
        self.write_ts("plan/nodes.ts", "getNodeFromPlan", "planNodes, nodeId", TS_PLACEHOLDER_BODY)
        env = self.stub_env("exec sleep 5")

        with mock.patch.object(tree_sitter_xml, "TREE_SITTER_TIMEOUT_SECONDS", 0.2):
            result = self.shapes_with_env(env, "plan/nodes.ts")

        self.assertEqual(1, len(result.notes))
        self.assertIn("tree-sitter did not run: TimeoutExpired", result.notes[0])

    def test_a_cli_that_cannot_start_is_a_did_not_run_note(self):
        self.write_ts("plan/nodes.ts", "getNodeFromPlan", "planNodes, nodeId", TS_PLACEHOLDER_BODY)
        env = {
            tree_sitter_xml.TREE_SITTER_ENV: str(self.stub_dir / "missing-cli"),
            tree_sitter_xml.PARSER_DIR_ENV: str(self.stub_dir),
        }

        result = self.shapes_with_env(env, "plan/nodes.ts")

        self.assertEqual(1, len(result.notes))
        self.assertIn("tree-sitter did not run: FileNotFoundError", result.notes[0])


class TypeScriptNoteTest(ShapeRepoTestCase):
    def setUp(self):
        super().setUp()
        self.write("lib/find.ts", FIND_BY_KEY_TS)
        self.write("lib/find.py", FIND_BY_KEY_PY)
        self.write("plan/nodes.py", RENAMED_COPY_PY)

    def result_with_env(self, **env):
        with mock.patch.dict(os.environ, env):
            return self.shapes("plan/nodes.py")

    def test_a_missing_cli_is_a_note_and_python_still_compares(self):
        with (
            mock.patch.object(tree_sitter_xml.shutil, "which", return_value=None),
            mock.patch.dict(os.environ, {}, clear=False),
        ):
            os.environ.pop(tree_sitter_xml.TREE_SITTER_ENV, None)
            result = self.shapes("plan/nodes.py")

        self.assertEqual(["TypeScript functions not read: tree-sitter CLI not found"], result.notes)
        self.assertEqual(1, len(result.pairs))

    def test_a_missing_grammar_is_a_note_naming_the_file(self):
        empty = self.root / "no-grammars"
        empty.mkdir()

        result = self.result_with_env(
            **{tree_sitter_xml.TREE_SITTER_ENV: "tree-sitter", tree_sitter_xml.PARSER_DIR_ENV: str(empty)}
        )

        self.assertEqual(1, len(result.notes))
        self.assertIn(str(empty / "typescript.so"), result.notes[0])

    def test_output_that_is_not_xml_is_a_note_that_names_the_expected_form(self):
        stub = self.root / "stub-tree-sitter"
        stub.write_text("#!/bin/sh\necho 'not xml at all'\n")
        stub.chmod(stub.stat().st_mode | stat.S_IXUSR)
        grammars = self.root / "grammars"
        grammars.mkdir()
        (grammars / "typescript.so").write_text("")

        result = self.result_with_env(
            **{tree_sitter_xml.TREE_SITTER_ENV: str(stub), tree_sitter_xml.PARSER_DIR_ENV: str(grammars)}
        )

        self.assertEqual(1, len(result.notes))
        self.assertIn("tree-sitter output did not parse", result.notes[0])
        self.assertIn("<sources>", result.notes[0])
        self.assertEqual(1, len(result.pairs))


FIND_BY_KEY_RS = """\
pub fn find_by_key<'a>(items: &'a [Item], wanted: &str) -> Option<&'a Item> {
    if items.is_empty() {
        return None;
    }
    for item in items {
        if item.id == wanted {
            return Some(item);
        }
    }
    None
}
"""

RENAMED_COPY_RS = """\
/// Look up a node by key.
pub fn get_node_from_plan<'b>(plan_nodes: &'b [PlanNode], node_id: &str) -> Option<&'b PlanNode> {
    #[allow(clippy::needless_return)]
    if plan_nodes.is_empty() {
        /* outer /* nested */ comment */
        return None;
    }
    for node in plan_nodes {
        if node.key == node_id {
            return Some(node);
        }
    }
    None
}
"""

COUNT_UNDER_RS = """\
fn count_under(values: &[i64], limit: i64) -> usize {
    let mut total = 0usize;
    for value in values {
        if *value < limit {
            total += 1;
        }
    }
    total
}
"""

COUNT_UP_TO_RS = COUNT_UNDER_RS.replace("count_under", "tally_up_to").replace("*value < limit", "*value <= limit")

DAILY_TOTALS_SQL = """\
CREATE VIEW v_daily_cost AS
WITH daily_totals AS (
    SELECT
        t.day AS bucket,
        COUNT(*) AS row_count,
        SUM(t.cost_usd) AS total_amount
    FROM ledger_rows t
    WHERE t.cost_usd > 0
      AND t.kind = 'turn'
    GROUP BY t.day
)
SELECT * FROM daily_totals;
"""

RENAMED_DAILY_SQL = """\
-- Summary of token counts per session day
WITH session_totals(bucket, row_count, total_amount) AS NOT MATERIALIZED (
    SELECT
        r.session_day AS day_key,
        COUNT(*) AS n,
        SUM(r.tokens) AS total_tokens
    FROM events r
    WHERE r.tokens > 10
      AND r.event_type = 'msg'
    GROUP BY r.session_day
),
extra_cte AS (
    SELECT x.a, x.b, x.c FROM other_table x WHERE x.a = 1 AND x.b = 2 AND x.c = 3
)
SELECT * FROM session_totals;
"""

NEAR_DAILY_SQL = DAILY_TOTALS_SQL.replace("daily_totals", "near_totals").replace("t.cost_usd > 0", "t.cost_usd >= 0")


class RustShapeTest(ShapeRepoTestCase):
    def test_renamed_rust_fn_is_a_renamed_copy_pair(self):
        self.write("src/finders.rs", FIND_BY_KEY_RS)
        self.write("src/nodes.rs", RENAMED_COPY_RS)

        result = self.shapes("src/nodes.rs")

        self.assertEqual([("get_node_from_plan", "find_by_key", 0)], self.pair_names(result))

    def test_one_token_rust_variant_is_a_near_match_pair(self):
        self.write("src/counts.rs", COUNT_UNDER_RS)
        self.write("src/tally.rs", COUNT_UP_TO_RS)

        result = self.shapes("src/tally.rs")

        self.assertEqual([("tally_up_to", "count_under", 1)], self.pair_names(result))

    def test_trait_decls_and_fn_pointer_types_are_skipped_and_raw_strings_do_not_break_braces(self):
        code = (
            "trait Finder { fn find(&self, key: &str) -> Option<usize>; }\n"
            "type Callback = fn(i32) -> i32;\n"
            "fn with_raw_str(items: &[Item], wanted: &str) -> Option<&Item> {\n"
            '    let _s = r#"not a brace } { fn fake() {}"#;\n'
            "    let _c = '}';\n"
            "    if items.is_empty() { return None; }\n"
            "    for item in items { if item.id == wanted { return Some(item); } }\n"
            "    None\n"
            "}\n"
        )
        self.write("src/raw.rs", code)
        read = shape_clones.read_functions(self.root)
        self.assertEqual(["with_raw_str"], [shape.name for shape in read.shapes])


class SqlCteShapeTest(ShapeRepoTestCase):
    def test_renamed_sql_cte_is_a_renamed_copy_pair(self):
        self.write("views/daily.sql", DAILY_TOTALS_SQL)
        self.write("views/sessions.sql", RENAMED_DAILY_SQL)

        result = self.shapes("views/sessions.sql")

        self.assertEqual([("session_totals", "daily_totals", 0)], self.pair_names(result))

    def test_one_token_sql_cte_variant_is_a_near_match_pair(self):
        self.write("views/daily.sql", DAILY_TOTALS_SQL)
        self.write("views/near.sql", NEAR_DAILY_SQL)

        result = self.shapes("views/near.sql")

        self.assertEqual([("near_totals", "daily_totals", 1)], self.pair_names(result))

    def test_multiple_ctes_in_one_with_clause_are_all_extracted(self):
        self.write("views/sessions.sql", RENAMED_DAILY_SQL)

        read = shape_clones.read_functions(self.root)

        self.assertEqual(["session_totals", "extra_cte"], [shape.name for shape in read.shapes])


if __name__ == "__main__":
    unittest.main()
