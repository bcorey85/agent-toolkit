import itertools
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

import toolkit_paths

CLAUDE_DIR = toolkit_paths.CLAUDE_DIR
SCRIPT = pathlib.Path(os.environ.get("ADR_FLOW_PATH") or CLAUDE_DIR / "skills/adr/scripts/adr_flow.py")
SCRIPT_UTILS = pathlib.Path(os.environ.get("ADR_SCRIPT_UTILS_PATH") or CLAUDE_DIR / "scripts/lib/script_utils.py")
RESOLVE_SCRIPT = pathlib.Path(os.environ.get("ADR_RESOLVE_SCRIPT") or CLAUDE_DIR / "scripts/tools/resolve-task-dir.sh")
TEMPLATE = pathlib.Path(os.environ.get("ADR_TEMPLATE") or CLAUDE_DIR / "skills/adr/adr-template.md")
PLANS, DECISIONS = "docs/plans", "docs/decisions"
GIT_ENV = {
    "GIT_AUTHOR_NAME": "t",
    "GIT_AUTHOR_EMAIL": "t@example.com",
    "GIT_COMMITTER_NAME": "t",
    "GIT_COMMITTER_EMAIL": "t@example.com",
    "GIT_CONFIG_GLOBAL": "/dev/null",
    "GIT_CONFIG_SYSTEM": "/dev/null",
}

GOOD_ADR = (
    "# LED-5: Yield view\n\n"
    "- **Status**: Accepted\n- **PR**: `(pending)`\n- **Date**: 2026-10-20\n"
    "- **Reversibility**: two-way door — cheap to undo\n\n"
    "## TL;DR\n\nOne sentence. Two sentences.\n\n"
    "## Problem\n\nLine one.\n\n## Decision\n\nLine one.\n\n"
    "## Alternatives rejected\n\n- **Other** — why not.\n\n"
    "## Assumptions\n\n- valid while single-region\n\n## Watch out for\n\n- drift\n"
)

TEMPLATE_SKELETON = (
    "# ABC-XXX: [Feature name from ticket]\n\n"
    "- **Status**: Accepted\n- **Supersedes**: [ABC-YYY](link) — omit if none\n"
    "- **Ticket**: [ABC-XXX](jira-url)\n- **PR**: `(pending)` — normal at creation\n"
    "- **Date**: YYYY-MM-DD\n- **Reversibility**: two-way door — [one clause] | one-way door — [one clause]\n\n"
    "## TL;DR\n\n[≤3 sentences. Written last.]\n\n## Problem\n\n[1–2 paras]\n\n## Decision\n\n[1–2 paras]\n\n"
    "## Alternatives rejected\n\n- **[Option]** — [why not, 1–3 sentences]\n\n"
    '## Assumptions\n\n- [Checkable condition: "valid while …" / "revisit if …"]\n\n'
    "## Watch out for\n\n- [Latent risk, drift, hidden coupling, deliberate non-goal, or an anti-pattern]\n"
)


def install_into_home(home):
    installed = home / ".claude/skills/adr/scripts/adr_flow.py"
    lib_dst = home / ".claude/scripts/lib"
    pairs = [
        (SCRIPT, installed),
        (SCRIPT_UTILS, lib_dst / "script_utils.py"),
        *[(p, lib_dst / p.name) for p in SCRIPT_UTILS.parent.glob("*.py") if p != SCRIPT_UTILS],
        (RESOLVE_SCRIPT, home / ".claude/scripts/tools/resolve-task-dir.sh"),
        (TEMPLATE, home / ".claude/skills/adr/adr-template.md"),
    ]
    for source, target in pairs:
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(source, target)
    return installed


class AdrFlowTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._home_temp = tempfile.TemporaryDirectory()
        cls.home = pathlib.Path(cls._home_temp.name).resolve() / "home"
        cls.installed_script = install_into_home(cls.home)

    @classmethod
    def tearDownClass(cls):
        cls._home_temp.cleanup()

    def setUp(self):
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        self.temp_root = pathlib.Path(temp_dir.name).resolve()
        self._repo_count = 0
        self.repo, self.gh = self.new_repo(), self.fake_gh()

    def new_repo(self, branch="feature/yield-view"):
        self._repo_count += 1
        repo = self.temp_root / f"repo{self._repo_count}"
        repo.mkdir()
        self.git("init", "-q", "-b", branch, cwd=repo)
        (repo / "README.md").write_text("hello\n")
        self.git("add", "README.md", cwd=repo)
        self.git("commit", "-q", "-m", "init", cwd=repo)
        return repo

    def fresh_task(self, name="LED-5-yield-view", commit=True):
        self.repo = self.new_repo()
        return self.make_task_dir(name, commit=commit)

    def git(self, *args, cwd=None):
        return subprocess.run(
            ["git", *args],
            cwd=cwd or self.repo,
            env={**os.environ, **GIT_ENV},
            check=True,
            capture_output=True,
            text=True,
        ).stdout

    def write(self, rel_path, body):
        path = self.repo / rel_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body)
        return path

    def commit(self, *paths, msg="c", at=None):
        self.git("add", *paths)
        env = {**os.environ, **GIT_ENV, **({"GIT_COMMITTER_DATE": at, "GIT_AUTHOR_DATE": at} if at else {})}
        subprocess.run(["git", "commit", "-q", "-m", msg], cwd=self.repo, env=env, check=True, capture_output=True)

    def fake_gh(self, *, view_url=None, list_json=None, log_path=None):
        lines = ["#!/usr/bin/env python3", "import json, sys"]
        if log_path is not None:
            lines.append(f'open({str(log_path)!r}, "a").write(json.dumps(sys.argv[1:]) + "\\n")')
        if view_url is not None:
            lines.append(f'if sys.argv[1:3] == ["pr", "view"]: print({view_url!r}); sys.exit(0)')
        elif list_json is not None:
            lines.append('if sys.argv[1:3] == ["pr", "view"]: sys.exit(1)')
            lines.append(f"print({list_json!r}); sys.exit(0)")
        lines.append("sys.exit(1)")
        path = self.temp_root / f"gh{len(list(self.temp_root.glob('gh*')))}"
        path.write_text("\n".join(lines) + "\n")
        path.chmod(0o755)
        return path

    def make_task_dir(self, name="LED-5-yield-view", commit=True):
        for fn in ("00-ticket.md", "01-questions.md", "02-research.md", "03-decisions.md", "spec.md"):
            body = "# t\n**URL:** https://jira.example/LED-5\n" if fn == "00-ticket.md" else f"body of {fn}\n"
            self.write(f"{PLANS}/{name}/{fn}", body)
        if commit:
            self.commit(PLANS, msg="plan")
        return f"{PLANS}/{name}"

    def write_adr(self, name="LED-5-yield-view.md", body=GOOD_ADR, *, commit=False, at=None):
        adr = self.write(f"{DECISIONS}/{name}", body)
        if commit:
            self.commit(DECISIONS, msg="adr", at=at)
        return adr

    def abs(self, rel_path):
        return str(self.repo / rel_path)

    def run_flow(self, *args, cwd=None, interpreter=sys.executable):
        env = {k: v for k, v in os.environ.items() if not k.startswith("ADR_") and k != "PYTHONPATH"}
        env.update({**GIT_ENV, "HOME": str(self.home), "ADR_GH": str(self.gh)})
        return subprocess.run(
            [interpreter, str(self.installed_script), *args],
            cwd=cwd or self.repo,
            env=env,
            capture_output=True,
            text=True,
        )

    def finish(self, adr, task_dir=None, *extra, verb="finish"):
        args = [verb, str(adr)]
        if task_dir is not None:
            args.extend(["--task-dir", task_dir if os.path.isabs(task_dir) or task_dir == "" else self.abs(task_dir)])
        return self.run_flow(*args, *extra)

    def check_adr(self, body, name="c.md"):
        return self.run_flow("check", str(self.write(f"{DECISIONS}/{name}", body)))

    def assert_res(self, res, code, *need, forbid=(), err=False):
        self.assertEqual(res.returncode, code, res.stdout + res.stderr)
        stream = res.stderr if err else res.stdout
        for text in need:
            self.assertIn(text, stream)
        for text in forbid:
            self.assertNotIn(text, stream)
        return res

    def assert_refused(self, task_dir_arg, expected=None, absolute=True):
        adr = self.repo / DECISIONS / "a.md"
        if not adr.exists():
            self.write_adr("a.md")
        arg = self.abs(task_dir_arg) if absolute and not os.path.isabs(task_dir_arg) else task_dir_arg
        need = ("REFUSED delete", expected) if expected else ("REFUSED delete",)
        self.assert_res(self.run_flow("finish", str(adr), "--task-dir", arg), 2, *need)
        self.assertTrue(adr.exists())

    # prep

    def test_prep_fields_template_size_and_missing_source(self):
        td = self.make_task_dir()
        before = self.git("status", "--porcelain=v1", "--ignored")
        need = (
            f"task dir: {self.abs(td)}",
            f"- {self.abs(td)}/spec.md (1 lines)",
            f"- {self.abs(td)}/03-decisions.md (1 lines)",
            "ticket url: https://jira.example/LED-5",
            "PR: (pending)",
            f"target: {self.abs(DECISIONS)}/LED-5-yield-view.md",
            "ADR Template",
        )
        res = self.assert_res(self.run_flow("prep", "LED-5"), 0, *need, forbid=("body of spec.md",))
        self.assertEqual(self.git("status", "--porcelain=v1", "--ignored"), before)
        self.assertLess(res.stdout.index("target:"), res.stdout.index("ADR Template"))
        self.assertIn("Model still does:", res.stdout.splitlines()[-1])
        self.assertNotIn("gate", res.stdout.splitlines()[-1])

        (self.repo / td / "02-research.md").unlink()
        self.assert_res(self.run_flow("prep", "LED-5"), 0, f"- {self.abs(td)}/02-research.md (missing)")

        self.write(f"{td}/spec.md", "line of spec text\n" * 20000)
        self.write(f"{td}/03-decisions.md", "line of decision text\n" * 20000)
        huge = self.assert_res(self.run_flow("prep", "LED-5"), 0, "(20000 lines)", "target:")
        self.assertLess(len(huge.stdout.encode()), 15000)
        self.assertIn("Model still does:", huge.stdout.splitlines()[-1])

    def test_prep_pr_detection_and_collision(self):
        self.make_task_dir()
        self.gh = self.fake_gh(view_url="https://github.com/o/r/pull/3")
        self.assert_res(self.run_flow("prep", "LED-5"), 0, "PR: https://github.com/o/r/pull/3")

        log_path = self.temp_root / "gh-calls.log"
        self.gh = self.fake_gh(list_json='[{"url": "https://github.com/o/r/pull/7"}]', log_path=log_path)
        self.assert_res(self.run_flow("prep", "LED-5"), 0, "PR: https://github.com/o/r/pull/7")
        calls = [json.loads(line) for line in log_path.read_text().splitlines()]
        list_call = next(c for c in calls if c[:2] == ["pr", "list"])
        self.assertEqual(list_call[list_call.index("--head") + 1], "feature/yield-view")
        self.assertEqual(list_call[list_call.index("--state") + 1], "all")
        self.assertNotIn("--search", list_call)

        self.write_adr()
        self.assert_res(self.run_flow("prep", "LED-5"), 0, "COLLISION")

        self.git("branch", "-m", "main")
        main_log = self.temp_root / "gh-main.log"
        self.gh = self.fake_gh(list_json='[{"url": "https://github.com/o/r/pull/7"}]', log_path=main_log)
        self.assert_res(self.run_flow("prep", "LED-5"), 0, "PR: (pending)")
        self.assertFalse(main_log.exists())

    def test_prep_ticket_key_and_target_slug_cases(self):
        cases = [
            ("feature/yield-view", "fuzzy-filter", [f"{PLANS}/fuzzy-filter"], ("ticket key: (none)", "yield-view.md")),
            ("LED-9-health-doctor", "LED-5-yield-view", ["LED-5"], ("ticket key: LED-5", "LED-5-yield-view.md")),
            ("LED-9-health-doctor", None, ["LED-5"], ("ticket key: LED-5", f"/{DECISIONS}/LED-5.md")),
            ("LED-5-yield-view", None, [], ("no spec", "ticket key: LED-5", "LED-5-yield-view.md")),
            ("feature/LED-5-yield-view", None, [], ("LED-5-yield-view.md",)),
            ("feature/phase-6-static-render", None, [], ("ticket key: (none)", "phase-6-static-render.md")),
            ("phase-6-static-render", None, [], ("ticket key: (none)", "ask the user for a name")),
        ]
        for branch, task, args, expected in cases:
            with self.subTest(branch=branch, task=task):
                self.repo = self.new_repo(branch=branch)
                if task:
                    self.make_task_dir(task)
                res = self.assert_res(self.run_flow("prep", *args), 0, *expected, "ADR Template")
                self.assertRegex(res.stdout, r"date: \d{4}-\d{2}-\d{2}")

    def test_prep_ambiguous_legacy_and_old_style_dirs(self):
        self.make_task_dir("LED-5-a")
        self.make_task_dir("LED-5-b")
        ambig = self.run_flow("prep", "LED-5")
        self.assert_res(ambig, 0, "AMBIGUOUS", f"- {self.abs(PLANS)}/LED-5-a", "rerun: python3", forbid=("target:",))
        self.assertNotIn("keep", ambig.stdout.split("rerun:")[1].splitlines()[0])
        self.assert_res(self.run_flow("prep", "LED-5 keep"), 0, 'prep "<one candidate path above> keep"')

        self.repo = self.new_repo()
        self.write(f"{PLANS}/LED-5-old.md", "legacy body\n")
        need = (f"legacy flat plan: {self.abs(PLANS)}/LED-5-old.md", "finish takes no --task-dir")
        self.assert_res(self.run_flow("prep", "LED-5"), 0, *need, forbid=("legacy body",))

        self.repo = self.new_repo(branch="main")
        self.write("docs/eng-specs/RES-2-queue-tui/RES-2-02-research.md", "r\n")
        self.write("docs/eng-specs/RES-2-queue-tui/RES-2-03-design.md", "d1\nd2\n")
        old_need = (
            "finish takes no --task-dir",
            f"- {self.abs('docs/eng-specs/RES-2-queue-tui')}/RES-2-02-research.md (1 lines)",
            "RES-2-03-design.md (2 lines)",
            f"target: {self.abs(DECISIONS)}/RES-2-queue-tui.md",
        )
        self.assert_res(self.run_flow("prep", "RES-2"), 0, *old_need, forbid=("(missing)",))

    def test_prep_keep_trigger_and_refusals(self):
        td = self.make_task_dir()
        ka = self.make_task_dir("LED-7-keepalive")
        for arg, expect_keep, expect_text in (
            ("LED-5 keep", True, f"task dir: {self.abs(td)}"),
            ("LED-5 Keep", True, "ticket key: LED-5"),
            ("LED-5", False, "ticket key: LED-5"),
            (f"{PLANS}/LED-7-keepalive", False, f"task dir: {self.abs(ka)}"),
        ):
            with self.subTest(arg=arg):
                res = self.assert_res(self.run_flow("prep", arg), 0, expect_text)
                if expect_keep:
                    self.assertIn("--keep-task-dir", res.stdout.splitlines()[-1])
                else:
                    self.assertNotIn("--keep-task-dir", res.stdout)

        self.write("src/app/main.py", "code\n")
        self.write("src/app/.git-notes", "x\n")
        bad = self.assert_res(self.run_flow("prep", "src/app"), 1, f"not a task dir: {self.abs('src/app')}", err=True)
        self.assertNotIn("main.py", bad.stdout)

        self.write(f"{PLANS}/a.b/spec.md", "s\n")
        self.assert_res(self.run_flow("prep", f"{PLANS}/a.b"), 1, "not a task dir", err=True)

        msg = "prep takes one path or ticket key plus an optional keep; got: LED-5 keep it"
        extra = self.assert_res(self.run_flow("prep", "LED-5 keep it"), 1, msg, err=True)
        self.assertEqual(extra.stdout, "")
        self.assert_res(self.run_flow("prep", cwd=self.temp_root), 1, "not inside a git repository", err=True)

    @unittest.skipUnless(toolkit_paths.PRE_314_PYTHON, "needs a Python older than 3.14")
    def test_prep_refuses_long_text_instead_of_crashing(self):
        long_text = "LED-5 " + "and also rewrite the decision record from scratch " * 8
        res = self.run_flow("prep", long_text, interpreter=toolkit_paths.PRE_314_PYTHON)
        msg = "prep takes one path or ticket key plus an optional keep"
        self.assert_res(res, 1, msg, forbid=("Traceback",), err=True)

    def test_prep_reports_a_failing_git_call_without_a_traceback(self):
        fake_bin = self.temp_root / "fakebin"
        fake_bin.mkdir()
        fake_git = fake_bin / "git"
        script = (
            f'#!/bin/sh\nfor w in "$@"; do [ "$w" = symbolic-ref ] && exit 128; done\nexec {shutil.which("git")} "$@"\n'
        )
        fake_git.write_text(script)
        fake_git.chmod(0o755)
        self.gh = self.fake_gh(view_url="https://github.com/o/r/pull/3")
        self.make_task_dir()
        orig = os.environ["PATH"]
        os.environ["PATH"] = f"{fake_bin}:{orig}"
        self.addCleanup(os.environ.__setitem__, "PATH", orig)
        res = self.assert_res(self.run_flow("prep", "LED-5"), 1, forbid=("Traceback",), err=True)
        self.assertTrue(res.stderr.startswith("adr-flow:"), res.stderr)

    # check

    def test_check_accepts_valid_adr_variants(self):
        g = GOOD_ADR
        ok_lines = itertools.chain(
            ("[doc](https://x.example)", "[a](docs/a.md)", "[b](file.md)", "[c](#anchor)"),
            ("- [x] done", "- [ ] todo", "write `ABC-XXX` as the key"),
        )
        dec = "## Decision\n\nLine one."
        variants = {
            "good": g,
            "addenda": g + "\n## Addenda\n\n- **2026-10-20** — outcome: fine\n\n## Related\n\n- eng-arch\n",
            "abbrev": g.replace(
                "One sentence. Two sentences.", "Use a store, e.g. redis, i.e. a cache. Second. Third."
            ),
            "comment_code": g.replace(dec, "## Decision\n\nWrite `<!--` to open a comment."),
            "html_comment": g + "\n## Addenda\n\n<!-- [what happened] -->\n",
            "links_fenced": g.replace(
                dec, "## Decision\n\nSee [the doc](https://x.example) and `items[0]`.\n\n```\nx = [1, 2]\n```"
            ),
            **{f"ok_{i}": g.replace(dec, f"{dec}\n\n{s}") for i, s in enumerate(ok_lines)},
        }
        for label, body in variants.items():
            with self.subTest(label=label):
                res = self.assert_res(self.check_adr(body, f"{label}.md"), 0)
                self.assertNotIn("ModuleNotFoundError", res.stderr)

    def test_check_fails_caps_and_fenced_heading(self):
        caps = {"Problem": 9, "Decision": 9, "Alternatives rejected": 13, "Assumptions": 7, "Watch out for": 11}
        for section, count in caps.items():
            with self.subTest(section=section):
                extra = "".join(f"- extra {n}\n" for n in range(count))
                body = GOOD_ADR.replace(f"## {section}\n\n", f"## {section}\n\n{extra}\n", 1)
                self.assert_res(self.check_adr(body, "cap.md"), 1, f"`{section}` has")

        extra = "".join(f"- extra {n}\n" for n in range(9))
        body = GOOD_ADR.replace("## Decision\n\nLine one.\n", f"## Decision\n\n```\n## Problem\n```\n{extra}")
        res = self.check_adr(body)
        self.assert_res(res, 1, "`Decision` has 12 lines, cap 8", forbid=("repeats", "`Problem` is empty"))

    def test_check_fails_invalid_adr_variants(self):
        g = GOOD_ADR
        dec = "## Decision\n\nLine one."
        tokens = ("[repo#NNN](pr-url)", "[ABC-YYY](link)", "see ABC-XXX here", "repo#NNN", "[x](plain)")
        skel_need = (
            "unfilled placeholder: - **[Option]** — [why not, 1–3 sentences]",
            "`TL;DR` is empty or only placeholders",
            "`Problem` is empty or only placeholders",
            "header `Date` is `YYYY-MM-DD`",
            "unfilled placeholder: - **Ticket**: [ABC-XXX](jira-url)",
            "unfilled placeholder: - **Supersedes**: [ABC-YYY](link)",
            "unfilled placeholder: # ABC-XXX: [Feature name from ticket]",
        )
        alt = "- **Other** — why not.\n"
        tldr = "One sentence. Two sentences."
        prob = "## Problem\n\nLine one."
        unknown = (
            "unknown section `## Consequences`",
            "`## Watch out for`",
            "`## Addenda`",
            "use ### for a sub-heading",
        )
        cases = [
            ("tldr4", g.replace(tldr, "A. B. C. D."), ("TL;DR has 4 sentences",)),
            (
                "empty_aa",
                g.replace(alt, "").replace("- valid while single-region", "- [Checkable]"),
                ("`Alternatives rejected` is empty", "`Assumptions` is empty"),
            ),
            ("missing_sec", g.replace("## Watch out for\n\n- drift\n", ""), ("missing section `## Watch out for`",)),
            ("unknown_sec", g + "\n## Consequences\n\nRestated.\n", unknown),
            (
                "subsystem",
                g + "\n## Related\n\n- Eng-arch: `docs/architecture/[subsystem].md`\n",
                ("unfilled placeholder: - Eng-arch: `docs/architecture/[subsystem].md`",),
            ),
            (
                "opt_beside",
                g.replace(alt, alt + "- **[Option]** — [why not]\n"),
                ("unfilled placeholder: - **[Option]** — [why not]",),
            ),
            (
                "empty_tp",
                g.replace(tldr + "\n", "").replace(prob, "## Problem\n\n[1–2 paras]"),
                ("`TL;DR` is empty", "`Problem` is empty"),
            ),
            ("repeat", g + "\n## Problem\n\nSecond problem.\n", ("heading `## Problem` repeats line",)),
            ("skeleton", TEMPLATE_SKELETON, skel_need),
            *[(f"tok_{i}", g.replace(dec, f"{dec} {t}"), ("unfilled placeholder",)) for i, t in enumerate(tokens)],
            *[
                (
                    f"hdr_{f}",
                    "".join(ln for ln in g.splitlines(keepends=True) if f"**{f}**" not in ln),
                    (f"missing header bullet `- **{f}**",),
                )
                for f in ("Status", "Date", "Reversibility")
            ],
        ]
        for label, body, expected in cases:
            with self.subTest(label=label):
                self.assert_res(self.check_adr(body, f"{label}.md"), 1, *expected)

    # finish: delete and refusals

    def test_finish_deletes_valid_task_dirs(self):
        td = self.make_task_dir()
        adr = self.write_adr()
        self.assert_res(self.finish(adr, td), 0, f"Drafted to {adr}. Adjust?", "adr_flow.py check <path>")
        self.assertFalse((self.repo / td).exists())
        self.assertTrue(adr.exists())

        td = self.fresh_task()
        self.write(f"{td}/05-plan-review-r1.md", "x\n")
        self.write(f"{td}/spec.md", "edited\n")
        adr = self.write_adr("a.md")
        os.utime(adr, (time.time() + 1000, time.time() + 1000))
        self.assert_res(self.finish(adr, td), 0)
        self.assertFalse((self.repo / td).exists())

        td = self.fresh_task("fuzzy-filter")
        shards = itertools.chain(
            ("review-shard-A.md", "review-shard-B.md", "review-shard-seam.md", "spec-review-shard-a.md"),
            ("spec-review-shard-b.md", "plan-review-shard-a.md", "plan-review-shard-b.md", "plan-review-round1.md"),
            ("01-leak-check.md", "04-exploration.md", "05-plan-review-r1.md", "05-plan-review-r12.md"),
            ("acceptance-criteria.md", "06-backend-plan.md", "07-frontend-plan.md", "plan.md"),
            ("review-round1-shard-a.md", "review-round12-shard-seam.md"),
        )
        for name in shards:
            self.write(f"{td}/{name}", "x\n")
        self.assert_res(self.finish(self.write_adr(), td), 0)
        self.assertFalse((self.repo / td).exists())

        self.repo = self.new_repo()
        self.write(".gitignore", "/docs/plans/\n")
        self.commit(".gitignore", msg="ignore plans")
        ignored = f"{PLANS}/LED-5-ignored"
        self.write(f"{ignored}/plan.md", "# Plan\n")
        self.assert_res(self.finish(self.write_adr("LED-5-ignored.md"), ignored), 0)
        self.assertFalse((self.repo / ignored).exists())

    def test_finish_without_task_dir_deletes_nothing_and_prompts_recheck(self):
        td = self.make_task_dir()
        self.assert_res(self.finish(self.write_adr("a.md")), 0, "adr_flow.py check <path>")
        self.assertTrue((self.repo / td).exists())

    def test_finish_freshness_for_untracked_and_moved_plan_files(self):
        td = self.make_task_dir()
        outside = self.write("notes/05-plan-review-r2.md", "moved in\n")
        os.utime(outside, (50, 50))
        adr = self.write_adr("a.md")
        time.sleep(0.05)
        moved = self.repo / td / "05-plan-review-r2.md"
        outside.rename(moved)
        self.assert_res(self.finish(adr, td), 2, "05-plan-review-r2.md")
        self.assertTrue(moved.exists())

        td = self.fresh_task()
        adr = self.write_adr("a.md")
        late = self.write(f"{td}/05-plan-review-r2.md", "late\n")
        os.utime(adr, (100, 100))
        os.utime(late, (200, 200))
        self.assert_res(self.finish(adr, td), 2, "newer than the draft")
        self.assertTrue(late.exists())
        self.assert_res(self.finish(adr, td, "--draft-is-current"), 0)
        self.assertFalse((self.repo / td).exists())

    def test_finish_ignored_plan_file_after_committed_draft_and_rebase(self):
        self.write(".gitignore", "05-plan-review-r*.md\n")
        td = self.make_task_dir()
        adr = self.write_adr()
        self.commit(".gitignore", DECISIONS, msg="adr")
        review = self.write(f"{td}/05-plan-review-r2.md", "ignored review\n")
        self.assert_res(self.finish(adr, td), 2, "newer than the draft")
        self.assertTrue(review.exists())
        self.assert_res(self.finish(adr, td, "--draft-is-current"), 0)

        self.repo = self.new_repo()
        self.write(".gitignore", "05-plan-review-r*.md\n")
        td = self.make_task_dir()
        adr = self.write_adr()
        self.commit(".gitignore", DECISIONS, msg="adr", at="2020-01-01T00:00:00Z")
        review = self.write(f"{td}/05-plan-review-r2.md", "ignored review\n")
        self.git("checkout", "-q", "-b", "main", "HEAD~2")
        self.write("other.txt", "moved main\n")
        self.commit("other.txt", msg="main moved")
        self.git("checkout", "-q", "feature/yield-view")
        self.git("rebase", "-q", "main")
        self.assertGreater(adr.stat().st_mtime_ns, review.stat().st_mtime_ns)
        self.assert_res(self.finish(adr, td), 2, "newer than the draft")
        self.assertTrue(review.exists())

    def test_finish_committed_draft_order_and_dirty_task_dir(self):
        for label in ("old", "same_second", "rebased"):
            with self.subTest(label=label):
                self.repo = self.new_repo()
                if label == "rebased":
                    self.git("checkout", "-q", "-b", "other")
                    adr = self.write_adr(commit=True, at="2099-01-01T00:00:00Z")
                    self.git("checkout", "-q", "feature/yield-view")
                    td = self.make_task_dir()
                    self.git("rebase", "-q", "other")
                elif label == "same_second":
                    adr = self.write_adr(commit=True, at="2030-01-01T00:00:00Z")
                    td = self.make_task_dir(commit=False)
                    self.commit(PLANS, msg="plan", at="2030-01-01T00:00:00Z")
                else:
                    adr = self.write_adr(commit=True, at="2020-01-01T00:00:00Z")
                    td = self.make_task_dir()
                res = self.assert_res(self.finish(adr, td), 2, "already committed and unchanged")
                self.assertTrue((self.repo / td / "spec.md").exists())
                if label == "old":
                    self.assertIn("--draft-is-current", res.stdout)
                    self.assert_res(self.finish(adr, td, "--draft-is-current"), 0)
                    self.assertFalse((self.repo / td).exists())

        td = self.fresh_task()
        adr = self.write_adr(commit=True)
        review = self.write(f"{td}/05-plan-review-r2.md", "new review\n")
        spec = self.write(f"{td}/spec.md", "edited spec\n")
        self.assert_res(self.finish(adr, td), 2, "uncommitted changes")
        self.assertTrue(review.exists())
        self.assertEqual(spec.read_text(), "edited spec\n")
        self.assert_res(self.finish(adr, td, "--draft-is-current"), 2)
        self.git("checkout", "--", f"{td}/spec.md")
        self.git("config", "status.showUntrackedFiles", "no")
        self.assert_res(self.finish(adr, td, "--draft-is-current"), 2, "task dir has uncommitted changes")
        self.assertTrue(review.exists())

    def test_finish_committed_draft_allowed_cases(self):
        td = self.make_task_dir(commit=False)
        adr = self.write_adr()
        self.git("add", PLANS)
        self.assert_res(self.finish(adr, td), 2, "STOP: staged entries")
        self.commit(DECISIONS, msg="plan and adr")
        self.assert_res(self.finish(adr, td), 0)
        self.assertFalse((self.repo / td).exists())

        td = self.fresh_task()
        self.assert_res(self.finish(self.write_adr(commit=True, at="2099-01-01T00:00:00Z"), td), 0)

        td = self.fresh_task()
        adr = self.write_adr(commit=True)
        self.write_adr(body=GOOD_ADR + "\n- edited\n")
        self.assert_res(self.finish(adr, td), 0)

    def test_keep_task_dir_flag_behaviors(self):
        td = self.make_task_dir()
        adr = self.write_adr()
        self.assert_res(self.finish(adr, td, "--keep-task-dir"), 0, f"task dir kept: {self.abs(td)}")
        self.assertTrue((self.repo / td / "spec.md").exists())
        self.assert_res(self.finish(adr, td, "--draft-is-current", "--keep-task-dir"), 0, "task dir kept")
        self.assert_res(self.finish(adr, None, "--keep-task-dir"), 0, "no task dir passed", forbid=("task dir kept",))

        gone = self.abs(f"{PLANS}/LED-5-gone")
        for arg, expected in (
            (gone, f"no task dir kept: {gone} is not a task dir"),
            (td, f"no task dir kept: {td} is not a task dir"),
            (self.abs(PLANS), f"no task dir kept: {self.abs(PLANS)} is not a task dir"),
            (self.abs("docs"), "no task dir kept"),
            ("", "no task dir kept: --task-dir is empty"),
        ):
            with self.subTest(arg=arg):
                res = self.run_flow("finish", str(adr), "--task-dir", arg, "--keep-task-dir")
                self.assert_res(res, 0, expected)
                self.assertNotRegex(res.stdout, r"(?<!no )task dir kept")

        inside = self.write(f"{td}/05-adr.md", GOOD_ADR)
        msg = "FAIL the draft lives inside the task dir; move it to the prep target"
        ref_msg = "REFUSED delete: the draft lives inside the task dir"
        self.assert_res(self.finish(inside, td, "--keep-task-dir"), 1, msg, forbid=("task dir kept",))
        self.assert_res(self.finish(inside, td), 2, ref_msg, forbid=("--keep-task-dir",))
        self.assertTrue((self.repo / td / "spec.md").exists())
        inside.unlink()

        self.write(f"{td}/notes.md", "user note\n")
        self.write(f"{td}/05-plan-review-r2.md", "staged\n")
        self.git("add", f"{td}/05-plan-review-r2.md")
        other = self.write_adr("LED-9-other.md")
        self.assert_res(self.finish(other, td), 2, "--keep-task-dir")
        self.assert_res(self.finish(other, td, "--keep-task-dir"), 0)
        self.assertTrue((self.repo / td / "notes.md").exists())
        self.assertTrue((self.repo / td / "05-plan-review-r2.md").exists())

        bad = self.write_adr("bad.md", GOOD_ADR.replace("## Decision", "## Decide"))
        self.assert_res(self.finish(bad, td, "--keep-task-dir"), 1, "FAIL")
        self.assertTrue((self.repo / td / "spec.md").exists())

        self.repo = self.new_repo()
        old = self.write_adr(commit=True, at="2020-01-01T00:00:00Z")
        td = self.make_task_dir()
        self.assert_res(self.finish(old, td, "--keep-task-dir"), 0)
        self.assertTrue((self.repo / td / "spec.md").exists())

    def test_finish_refusal_hints_and_other_ticket(self):
        td = self.make_task_dir("LED-9-health-doctor")
        adr = self.write_adr()
        self.assert_res(self.finish(adr, td), 2, "LED-5", "LED-9")
        self.assertTrue((self.repo / td / "spec.md").exists())
        missing = self.finish(adr, self.abs(f"{PLANS}/LED-5-gone"))
        self.assert_res(missing, 2, "Nothing was deleted", forbid=("Task dir kept",))

        self.write(f"{td}/notes.txt", "mine\n")
        self.assert_res(self.finish(adr, td), 2, "Task dir kept", "rerun finish with --keep-task-dir")

        hint = "Pass the absolute task dir printed by prep, or omit --task-dir."
        for arg in (td, "", self.abs(DECISIONS), self.abs(f"{PLANS}/LED-5-gone")):
            with self.subTest(arg=arg):
                res = self.run_flow("finish", str(adr), "--task-dir", arg)
                self.assert_res(res, 2, hint, forbid=("--keep-task-dir",))

    def test_finish_refuses_bad_paths_slugs_symlinks_and_other_repos(self):
        td = self.make_task_dir()
        self.write(f"{DECISIONS}/keep.md", "keep\n")
        for arg, expected in ((td, "is relative"), ("", "--task-dir is empty")):
            self.assert_refused(arg, expected, absolute=False)
            self.assertTrue((self.repo / td / "spec.md").exists())

        self.assert_refused(f"{PLANS}/LED-5-gone", "not a directory")
        for path in itertools.chain(
            (DECISIONS, PLANS, ".", "docs"),
            (f"{PLANS}/LED-5-yield-view/sub", f"{PLANS}/../decisions", f"{PLANS}/LED-5-yield-view/.."),
        ):
            with self.subTest(path=path):
                self.assert_refused(path, "not exactly one slug")
        self.assertTrue((self.repo / DECISIONS / "keep.md").exists())
        self.assertTrue((self.repo / td / "spec.md").exists())

        outside = self.temp_root / "outside/x"
        outside.mkdir(parents=True)
        (outside / "f.md").write_text("x\n")
        self.assert_refused(str(outside), "not exactly one slug")
        self.assertTrue((outside / "f.md").exists())

        other_repo = self.new_repo(branch="main")
        other_task = other_repo / PLANS / "LED-5-yield-view"
        other_task.mkdir(parents=True)
        (other_task / "04-exploration.md").write_text("uncommitted\n")
        self.assert_refused(str(other_task), "not exactly one slug")
        cross = self.run_flow("finish", str(self.write_adr("a.md")), "--task-dir", str(other_task), cwd=other_repo)
        self.assert_res(cross, 2, "not exactly one slug")
        self.assertTrue((other_task / "04-exploration.md").exists())

        for bad_slug in (".hidden", "has space", "a;b", "-lead", "a$b", "a.b"):
            with self.subTest(slug=bad_slug):
                (self.repo / PLANS / bad_slug).mkdir(parents=True, exist_ok=True)
                self.assert_refused(f"{PLANS}/{bad_slug}", "task-dir grammar")
                self.assertTrue((self.repo / PLANS / bad_slug).exists())

        victim = self.write("victim/precious.txt", "x\n").parent
        (self.repo / PLANS / "LED-5-link").symlink_to(victim)
        self.assert_refused(f"{PLANS}/LED-5-link", "symlink")
        self.assertTrue((victim / "precious.txt").exists())
        self.assertTrue((self.repo / PLANS / "LED-5-link").is_symlink())

        self.repo = self.new_repo()
        victim2 = self.repo / "victim"
        (victim2 / "LED-5-x").mkdir(parents=True)
        (self.repo / "docs").mkdir()
        (self.repo / PLANS).symlink_to(victim2)
        self.assert_refused(f"{PLANS}/LED-5-x", "symlink")
        self.assertTrue((victim2 / "LED-5-x").exists())

    def test_finish_refuses_non_plan_files_and_nested_git_repos(self):
        non_plans = itertools.chain(
            ("slices.md", "04-acceptance-criteria.md", "plan-review-shard-.md", "review-shard-1.md"),
            ("backend-plan.md", "06-api-plan.md", "review-round-shard-a.md", "review-round1-shard-.md"),
            ("notes.txt", "07-my-rollout-notes.md", "sub/05-plan-review-r1.md"),
        )
        for name in non_plans:
            with self.subTest(name=name):
                td = self.make_task_dir(f"LED-5-{name.replace('/', '-').split('.')[0]}")
                self.write(f"{td}/{name}", "mine\n")
                self.assert_refused(td, "not plan files" if "/" in name else name)
                self.assertTrue((self.repo / td / name).exists())

        td = self.make_task_dir("LED-5-diag")
        self.write(f"{td}/diagram.png", "v1\n")
        self.commit(PLANS, msg="diagram")
        self.assert_refused(td, "diagram.png")
        self.assertTrue((self.repo / td / "diagram.png").exists())
        self.write(f"{td}/diagram.png", "v2\n")
        self.assert_refused(td, "diagram.png")
        (self.repo / td / "diagram.png").unlink()
        self.assert_refused(td, "diagram.png")
        self.assertTrue((self.repo / td / "spec.md").exists())

        td = self.make_task_dir("LED-5-log")
        self.write(".gitignore", "*.log\n")
        self.commit(".gitignore", msg="ignore")
        self.write(f"{td}/run.log", "log\n")
        self.assert_refused(td, "run.log")

        for nested in (f"{PLANS}/LED-5-x", PLANS, "docs"):
            with self.subTest(nested=nested):
                self.repo = self.new_repo()
                self.write(f"{PLANS}/LED-5-x/spec.md", "s\n")
                self.git("init", "-q", cwd=self.repo / nested)
                self.write(f"{PLANS}/LED-5-x/04-exploration.md", "uncommitted\n")
                adr = self.write("ADR.md", GOOD_ADR) if nested == "docs" else self.write_adr("a.md")
                self.assert_res(self.finish(adr, f"{PLANS}/LED-5-x"), 2, "belongs to the git repository")
                self.assertTrue((self.repo / PLANS / "LED-5-x/spec.md").exists())

    def test_finish_refuses_hidden_edits_and_staged_entries(self):
        td = self.make_task_dir()
        self.git("update-index", "--skip-worktree", f"{td}/spec.md")
        self.write(f"{td}/spec.md", "edits git status cannot see\n")
        self.assert_refused(td, "hidden from git status")
        self.assertEqual((self.repo / td / "spec.md").read_text(), "edits git status cannot see\n")

        self.git("update-index", "--no-skip-worktree", f"{td}/spec.md")
        self.git("checkout", "--", f"{td}/spec.md")
        self.git("update-index", "--assume-unchanged", f"{td}/01-questions.md")
        self.assert_refused(td, "hidden from git status")

        td = self.fresh_task()
        staged = f"STOP: staged entries in the task dir: {td}/04-exploration.md"
        self.write(f"{td}/04-exploration.md", "new\n")
        self.git("add", f"{td}/04-exploration.md")
        self.assert_refused(td, staged)
        self.assertEqual(self.git("diff", "--cached", "--name-only").split(), [f"{td}/04-exploration.md"])
        self.assertTrue((self.repo / td / "04-exploration.md").exists())

        self.git("rm", "-q", "--cached", f"{td}/04-exploration.md")
        (self.repo / td / "04-exploration.md").unlink()
        self.git("mv", f"{td}/02-research.md", f"{td}/04-exploration.md")
        self.assert_refused(td, staged)
        self.assertTrue((self.repo / td / "04-exploration.md").exists())

        td = self.fresh_task()
        (self.repo / td / "02-research.md").rename(self.repo / td / "04-exploration.md")
        self.git("add", "-N", f"{td}/04-exploration.md")
        self.assert_res(self.finish(self.write_adr(), td), 0, forbid=("STOP: staged entries",))

    def test_finish_failed_check_close_and_no_adr_routes(self):
        td = self.make_task_dir()
        bad_body = GOOD_ADR.replace("- valid while single-region\n", "")
        adr = self.write_adr("bad.md", bad_body + "".join(f"- more {n}\n" for n in range(90)))
        self.assert_res(self.finish(adr, td), 1, "Nothing deleted", "note:")
        self.assertTrue((self.repo / td / "spec.md").exists())

        self.write(f"{td}/prior-work.md", "# Prior work\n")
        self.write_adr("bad.md", bad_body)
        self.assert_res(self.finish(adr, td, verb="finish-close"), 1)
        self.assertTrue((self.repo / td / "spec.md").is_file())
        self.assertNotEqual(self.run_flow("finish-close", "--no-adr", "--task-dir", self.abs(td)).returncode, 0)
        self.assertTrue((self.repo / td / "spec.md").is_file())

        self.write_adr("bad.md", GOOD_ADR)
        self.assert_res(self.finish(adr, td, verb="finish-close"), 0)
        self.assertFalse((self.repo / td).exists())

        td = self.fresh_task()
        self.write(f"{td}/notes.txt", "keep\n")
        self.assert_res(self.run_flow("finish", "--no-adr", "--task-dir", self.abs(td)), 2, "REFUSED delete:")
        self.assertTrue((self.repo / td / "notes.txt").exists())

        (self.repo / td / "notes.txt").unlink()
        self.assert_res(self.run_flow("finish", "--no-adr", "--task-dir", self.abs(td)), 0, f"deleted task dir: {td}")
        self.assertFalse((self.repo / td).exists())


if __name__ == "__main__":
    unittest.main()
