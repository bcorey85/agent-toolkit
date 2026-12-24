import json
import os
import shutil
import unittest

import toolkit_paths
from adr_flow_test_support import (
    DECISIONS,
    FAKE_GH_FOUND,
    FAKE_GH_VIEW,
    GOOD_ADR,
    PLANS,
    TEMPLATE_SKELETON,
    AdrFlowTestCase,
)


class AdrFlowTest(AdrFlowTestCase):
    # prep

    def test_prep_prints_short_fields_then_template_and_never_source_bodies(self):
        task_dir = self.make_task_dir()

        result = self.run_flow("prep", "LED-5")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(f"task dir: {self.absolute(task_dir)}", result.stdout)
        self.assertIn(f"- {self.absolute(task_dir)}/spec.md (1 lines)", result.stdout)
        self.assertIn(f"- {self.absolute(task_dir)}/03-decisions.md (1 lines)", result.stdout)
        self.assertNotIn("body of spec.md", result.stdout)
        self.assertIn("ticket url: https://jira.example/LED-5", result.stdout)
        self.assertIn("PR: (pending)", result.stdout)
        self.assertIn(f"target: {self.absolute(DECISIONS)}/LED-5-yield-view.md", result.stdout)
        self.assertIn("ADR Template", result.stdout)
        self.assertLess(result.stdout.index("target:"), result.stdout.index("ADR Template"))
        self.assertIn("Model still does:", result.stdout.splitlines()[-1])

    def test_prep_output_stays_small_for_huge_sources(self):
        task_dir = self.make_task_dir()
        self.write(f"{task_dir}/spec.md", "line of spec text\n" * 20000)
        self.write(f"{task_dir}/03-decisions.md", "line of decision text\n" * 20000)

        result = self.run_flow("prep", "LED-5")

        self.assertLess(len(result.stdout.encode()), 15000)
        self.assertIn("(20000 lines)", result.stdout)
        self.assertIn("target:", result.stdout)
        self.assertIn("Model still does:", result.stdout.splitlines()[-1])

    def test_prep_reports_missing_source_instead_of_skipping(self):
        task_dir = self.make_task_dir()
        (self.repo / PLANS / "LED-5-yield-view" / "02-research.md").unlink()

        result = self.run_flow("prep", "LED-5")

        self.assertIn(f"- {self.absolute(task_dir)}/02-research.md (missing)", result.stdout)

    def test_prep_empty_ticket_url_does_not_consume_next_line(self):
        task_dir = self.make_task_dir()
        self.write(f"{task_dir}/00-ticket.md", "# t\n**URL:**\nnotalink description text\n")

        result = self.run_flow("prep", "LED-5")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("notalink", result.stdout)

    def test_prep_pr_from_list_when_view_fails(self):
        self.make_task_dir()
        self.gh = self.fake_gh(FAKE_GH_FOUND)

        result = self.run_flow("prep", "LED-5")

        self.assertIn("PR: https://github.com/o/r/pull/7", result.stdout)

    def test_prep_pr_list_asks_for_the_branch_head_in_any_state(self):
        self.make_task_dir()
        log_path = self.use_logging_gh()

        self.run_flow("prep", "LED-5")

        calls = [json.loads(line) for line in log_path.read_text().splitlines()]
        list_call = next(call for call in calls if call[:2] == ["pr", "list"])
        self.assertEqual(list_call[list_call.index("--head") + 1], "feature/yield-view")
        self.assertEqual(list_call[list_call.index("--state") + 1], "all")
        self.assertNotIn("--search", list_call)

    def test_prep_pr_on_default_branch_is_pending_without_asking_gh(self):
        self.make_task_dir()
        self.git("branch", "-m", "main")
        log_path = self.use_logging_gh()

        result = self.run_flow("prep", "LED-5")

        self.assertIn("PR: (pending)", result.stdout)
        self.assertFalse(log_path.exists())

    def test_prep_pr_from_view(self):
        self.make_task_dir()
        self.gh = self.fake_gh(FAKE_GH_VIEW)

        result = self.run_flow("prep", "LED-5")

        self.assertIn("PR: https://github.com/o/r/pull/3", result.stdout)

    def test_prep_flags_collision(self):
        self.make_task_dir()
        self.write(f"{DECISIONS}/LED-5-yield-view.md", GOOD_ADR)

        result = self.run_flow("prep", "LED-5")

        self.assertIn("COLLISION", result.stdout)

    def test_prep_slug_dir_without_ticket_uses_branch_slug(self):
        self.make_task_dir("fuzzy-filter")

        result = self.run_flow("prep", f"{PLANS}/fuzzy-filter")

        self.assertIn(f"target: {self.absolute(DECISIONS)}/yield-view.md", result.stdout)
        self.assertIn("ticket key: (none)", result.stdout)

    def test_prep_argument_ticket_wins_over_branch_ticket(self):
        self.make_task_dir("LED-5-yield-view")
        self.git("branch", "-m", "LED-9-health-doctor")

        result = self.run_flow("prep", "LED-5")

        self.assertIn("ticket key: LED-5", result.stdout)
        self.assertIn(f"target: {self.absolute(DECISIONS)}/LED-5-yield-view.md", result.stdout)

    def test_prep_argument_ticket_without_spec_wins_over_branch_ticket(self):
        self.git("branch", "-m", "LED-9-health-doctor")

        result = self.run_flow("prep", "LED-5")

        self.assertIn("ticket key: LED-5", result.stdout)
        self.assertIn(f"target: {self.absolute(DECISIONS)}/LED-5.md", result.stdout)

    def test_prep_no_spec_on_keyed_branch_keeps_branch_slug(self):
        self.git("branch", "-m", "LED-5-yield-view")

        result = self.run_flow("prep")

        self.assertIn("no spec", result.stdout)
        self.assertIn("ticket key: LED-5", result.stdout)
        self.assertIn(f"target: {self.absolute(DECISIONS)}/LED-5-yield-view.md", result.stdout)

    def test_prep_keyed_feature_branch_keeps_slug_after_prefix(self):
        self.git("branch", "-m", "feature/LED-5-yield-view")

        result = self.run_flow("prep")

        self.assertIn(f"target: {self.absolute(DECISIONS)}/LED-5-yield-view.md", result.stdout)

    def test_prep_area_slug_with_digits_is_not_a_ticket_key(self):
        self.git("branch", "-m", "feature/phase-6-static-render")

        result = self.run_flow("prep")

        self.assertIn("ticket key: (none)", result.stdout)
        self.assertIn(f"target: {self.absolute(DECISIONS)}/phase-6-static-render.md", result.stdout)

    def test_prep_unprefixed_area_branch_with_digits_has_no_key(self):
        self.git("branch", "-m", "phase-6-static-render")

        result = self.run_flow("prep")

        self.assertIn("ticket key: (none)", result.stdout)
        self.assertIn("ask the user for a name", result.stdout)

    def test_prep_ambiguous_lists_candidates_without_target_and_gives_rerun(self):
        self.make_task_dir("LED-5-a")
        self.make_task_dir("LED-5-b")

        result = self.run_flow("prep", "LED-5")

        self.assertEqual(result.returncode, 0)
        self.assertIn("AMBIGUOUS", result.stdout)
        self.assertIn(f"- {self.absolute(PLANS)}/LED-5-a", result.stdout)
        self.assertIn("rerun: python3", result.stdout)
        self.assertNotIn("target:", result.stdout)

    def test_prep_ambiguous_rerun_line_carries_the_keep_word(self):
        self.make_task_dir("LED-5-a")
        self.make_task_dir("LED-5-b")

        kept = self.run_flow("prep", "LED-5 keep")
        plain = self.run_flow("prep", "LED-5")

        self.assertIn('prep "<one candidate path above> keep"', kept.stdout)
        self.assertNotIn("keep", plain.stdout.split("rerun:")[1].splitlines()[0])

    def test_prep_legacy_flat_plan_lists_path_without_body(self):
        self.write(f"{PLANS}/LED-5-old.md", "legacy body\n")

        result = self.run_flow("prep", "LED-5")

        self.assertIn(f"legacy flat plan: {self.absolute(PLANS)}/LED-5-old.md", result.stdout)
        self.assertIn("finish takes no --task-dir", result.stdout)
        self.assertNotIn("legacy body", result.stdout)

    def test_prep_old_style_eng_specs_dir_lists_files_and_takes_no_task_dir(self):
        self.write("docs/eng-specs/RES-2-queue-tui/RES-2-02-research.md", "r\n")
        self.write("docs/eng-specs/RES-2-queue-tui/RES-2-03-design.md", "d1\nd2\n")
        self.git("branch", "-m", "main")

        result = self.run_flow("prep", "RES-2")

        self.assertIn("finish takes no --task-dir", result.stdout)
        self.assertIn(
            f"- {self.absolute('docs/eng-specs/RES-2-queue-tui')}/RES-2-02-research.md (1 lines)", result.stdout
        )
        self.assertIn("RES-2-03-design.md (2 lines)", result.stdout)
        self.assertNotIn("(missing)", result.stdout)
        self.assertIn(f"target: {self.absolute(DECISIONS)}/RES-2-queue-tui.md", result.stdout)

    def test_prep_refuses_a_directory_that_is_not_a_task_dir_without_reading_it(self):
        self.write("src/app/main.py", "code\n")
        self.write("src/app/.git-notes", "x\n")

        result = self.run_flow("prep", "src/app")

        self.assertEqual(result.returncode, 1)
        self.assertIn(f"not a task dir: {self.absolute('src/app')}", result.stderr)
        self.assertNotIn("main.py", result.stdout)

    def test_prep_refuses_a_docs_plans_dir_with_a_slug_outside_the_grammar(self):
        self.write(f"{PLANS}/a.b/spec.md", "s\n")

        result = self.run_flow("prep", f"{PLANS}/a.b")

        self.assertEqual(result.returncode, 1)
        self.assertIn("not a task dir", result.stderr)

    def test_prep_prints_the_date_without_a_slug_too(self):
        self.git("branch", "-m", "phase-6-static-render")

        result = self.run_flow("prep")

        self.assertIn("ask the user for a name", result.stdout)
        self.assertRegex(result.stdout, r"date: \d{4}-\d{2}-\d{2}")

    def test_prep_keep_word_resolves_the_rest_and_adds_the_keep_flag_to_the_finish_command(self):
        task_dir = self.make_task_dir()

        result = self.run_flow("prep", "LED-5 keep")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("ticket key: LED-5", result.stdout)
        self.assertIn(f"task dir: {self.absolute(task_dir)}", result.stdout)
        self.assertIn("--keep-task-dir", result.stdout.splitlines()[-1])

    def test_prep_without_the_keep_word_prints_no_keep_flag(self):
        self.make_task_dir()

        result = self.run_flow("prep", "LED-5")

        self.assertNotIn("--keep-task-dir", result.stdout)

    def test_prep_keep_word_is_matched_without_regard_to_case(self):
        self.make_task_dir()

        result = self.run_flow("prep", "LED-5 Keep")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("ticket key: LED-5", result.stdout)
        self.assertIn("--keep-task-dir", result.stdout.splitlines()[-1])

    def test_prep_refuses_extra_words_instead_of_guessing(self):
        self.make_task_dir()

        result = self.run_flow("prep", "LED-5 keep it")

        self.assertEqual(result.returncode, 1)
        self.assertIn("prep takes one path or ticket key plus an optional keep; got: LED-5 keep it", result.stderr)
        self.assertEqual(result.stdout, "")

    @unittest.skipUnless(toolkit_paths.PRE_314_PYTHON, "needs a Python older than 3.14")
    def test_prep_refuses_long_text_instead_of_crashing(self):
        long_text = "LED-5 " + "and also rewrite the decision record from scratch " * 8

        result = self.run_flow("prep", long_text, interpreter=toolkit_paths.PRE_314_PYTHON)

        self.assertEqual(result.returncode, 1)
        self.assertIn("prep takes one path or ticket key plus an optional keep", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_prep_keep_inside_a_word_is_not_a_trigger(self):
        task_dir = self.make_task_dir("LED-7-keepalive")

        result = self.run_flow("prep", f"{PLANS}/LED-7-keepalive")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(f"task dir: {self.absolute(task_dir)}", result.stdout)
        self.assertNotIn("--keep-task-dir", result.stdout)

    def test_prep_model_steps_do_not_repeat_the_gate(self):
        result = self.run_flow("prep", "LED-5")

        self.assertNotIn("gate", result.stdout.splitlines()[-1])

    def test_prep_no_spec_still_prints_template(self):
        result = self.run_flow("prep", "LED-5")

        self.assertEqual(result.returncode, 0)
        self.assertIn("no spec", result.stdout)
        self.assertIn("ADR Template", result.stdout)

    def test_prep_outside_repo_exits_1(self):
        result = self.run_flow("prep", cwd=self.temp_root)

        self.assertEqual(result.returncode, 1)
        self.assertIn("not inside a git repository", result.stderr)

    def test_prep_writes_nothing(self):
        self.make_task_dir()
        before = self.git("status", "--porcelain=v1", "--ignored")

        self.run_flow("prep", "LED-5")

        self.assertEqual(self.git("status", "--porcelain=v1", "--ignored"), before)

    def test_prep_reports_a_failing_git_call_without_a_traceback(self):
        fake_bin = self.temp_root / "fakebin"
        fake_bin.mkdir()
        real_git = shutil.which("git")
        fake_git = fake_bin / "git"
        fake_git.write_text(
            "#!/bin/sh\n"
            'for word in "$@"; do\n'
            '  if [ "$word" = symbolic-ref ]; then exit 128; fi\n'
            "done\n"
            f'exec {real_git} "$@"\n'
        )
        fake_git.chmod(0o755)
        self.gh = self.fake_gh(FAKE_GH_VIEW)
        self.make_task_dir()
        original_path = os.environ["PATH"]
        os.environ["PATH"] = f"{fake_bin}:{original_path}"
        self.addCleanup(os.environ.__setitem__, "PATH", original_path)

        result = self.run_flow("prep", "LED-5")

        self.assertEqual(result.returncode, 1, f"{result.stdout}{result.stderr}")
        self.assertTrue(result.stderr.startswith("adr-flow:"), result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    # check

    def test_check_accepts_good_adr(self):
        result = self.check_adr(GOOD_ADR)

        self.assertEqual(result.returncode, 0, result.stdout)

    def test_check_fails_each_cap(self):
        cases = {
            "Problem": 9,
            "Decision": 9,
            "Alternatives rejected": 13,
            "Assumptions": 7,
            "Watch out for": 11,
        }
        for section, line_count in cases.items():
            with self.subTest(section=section):
                body = GOOD_ADR.replace(
                    f"## {section}\n\n",
                    f"## {section}\n\n" + "".join(f"- extra {n}\n" for n in range(line_count)) + "\n",
                    1,
                )

                result = self.check_adr(body, "cap.md")

                self.assertEqual(result.returncode, 1)
                self.assertIn(f"`{section}` has", result.stdout)

    def test_check_fails_tldr_over_three_sentences(self):
        result = self.check_adr(GOOD_ADR.replace("One sentence. Two sentences.", "A. B. C. D."))

        self.assertEqual(result.returncode, 1)
        self.assertIn("TL;DR has 4 sentences", result.stdout)

    def test_check_fails_empty_alternatives_and_placeholder_assumptions(self):
        body = GOOD_ADR.replace("- **Other** — why not.\n", "").replace(
            "- valid while single-region", "- [Checkable condition]"
        )

        result = self.check_adr(body)

        self.assertEqual(result.returncode, 1)
        self.assertIn("`Alternatives rejected` is empty", result.stdout)
        self.assertIn("`Assumptions` is empty", result.stdout)

    def test_check_fails_missing_section(self):
        result = self.check_adr(GOOD_ADR.replace("## Watch out for\n\n- drift\n", ""))

        self.assertEqual(result.returncode, 1)
        self.assertIn("missing section `## Watch out for`", result.stdout)

    def test_check_fails_the_unfilled_template_skeleton(self):
        result = self.check_adr(TEMPLATE_SKELETON)

        self.assertEqual(result.returncode, 1)
        self.assertIn("unfilled placeholder: - **[Option]** — [why not, 1–3 sentences]", result.stdout)
        self.assertIn("`TL;DR` is empty or only placeholders", result.stdout)
        self.assertIn("`Problem` is empty or only placeholders", result.stdout)
        self.assertIn("header `Date` is `YYYY-MM-DD`", result.stdout)
        self.assertIn("unfilled placeholder: - **Ticket**: [ABC-XXX](jira-url)", result.stdout)
        self.assertIn("unfilled placeholder: - **Supersedes**: [ABC-YYY](link)", result.stdout)
        self.assertIn("unfilled placeholder: # ABC-XXX: [Feature name from ticket]", result.stdout)

    def test_check_fails_link_shaped_and_token_placeholders(self):
        for line in ("[repo#NNN](pr-url)", "[ABC-YYY](link)", "see ABC-XXX here", "repo#NNN", "[x](plain)"):
            with self.subTest(line=line):
                body = GOOD_ADR.replace("## Decision\n\nLine one.", f"## Decision\n\nLine one. {line}")

                result = self.check_adr(body, "link.md")

                self.assertEqual(result.returncode, 1, result.stdout)
                self.assertIn("unfilled placeholder", result.stdout)

    def test_check_accepts_real_links_checkboxes_and_tokens_in_code(self):
        for line in (
            "[doc](https://x.example)",
            "[a](docs/a.md)",
            "[b](file.md)",
            "[c](#anchor)",
            "- [x] done",
            "- [ ] todo",
            "write `ABC-XXX` as the key",
        ):
            with self.subTest(line=line):
                body = GOOD_ADR.replace("## Decision\n\nLine one.", f"## Decision\n\nLine one.\n\n{line}")

                result = self.check_adr(body, "ok.md")

                self.assertEqual(result.returncode, 0, result.stdout)

    def test_check_fails_unknown_level_two_section_and_names_the_allowed_ones(self):
        result = self.check_adr(GOOD_ADR + "\n## Consequences\n\nRestated.\n")

        self.assertEqual(result.returncode, 1)
        self.assertIn("unknown section `## Consequences`", result.stdout)
        self.assertIn("`## Watch out for`", result.stdout)
        self.assertIn("`## Addenda`", result.stdout)
        self.assertIn("use ### for a sub-heading", result.stdout)

    def test_check_fails_the_template_subsystem_placeholder_inside_inline_code(self):
        body = GOOD_ADR + "\n## Related\n\n- Eng-arch: `docs/architecture/[subsystem].md`\n"

        result = self.check_adr(body)

        self.assertEqual(result.returncode, 1)
        self.assertIn("unfilled placeholder: - Eng-arch: `docs/architecture/[subsystem].md`", result.stdout)

    def test_check_accepts_addenda_and_related_sections(self):
        body = GOOD_ADR + "\n## Addenda\n\n- **2026-10-20** — outcome: fine\n\n## Related\n\n- eng-arch\n"

        result = self.check_adr(body)

        self.assertEqual(result.returncode, 0, result.stdout)

    def test_check_abbreviations_do_not_end_a_sentence(self):
        body = GOOD_ADR.replace("One sentence. Two sentences.", "Use a store, e.g. redis, i.e. a cache. Second. Third.")

        result = self.check_adr(body)

        self.assertEqual(result.returncode, 0, result.stdout)

    def test_check_lone_comment_opener_in_inline_code_does_not_hide_later_sections(self):
        body = GOOD_ADR.replace("## Decision\n\nLine one.", "## Decision\n\nWrite `<!--` to open a comment.")

        result = self.check_adr(body)

        self.assertEqual(result.returncode, 0, result.stdout)

    def test_check_still_drops_a_real_html_comment(self):
        body = GOOD_ADR + "\n## Addenda\n\n<!-- [what happened] -->\n"

        result = self.check_adr(body)

        self.assertEqual(result.returncode, 0, result.stdout)

    def test_runs_from_an_install_shaped_home_with_no_pythonpath(self):
        adr = self.write(f"{DECISIONS}/c.md", GOOD_ADR)

        result = self.run_flow("check", str(adr))

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("ModuleNotFoundError", result.stderr)

    def test_check_fails_option_line_with_placeholders_beside_a_real_one(self):
        body = GOOD_ADR.replace("- **Other** — why not.\n", "- **Other** — why not.\n- **[Option]** — [why not]\n")

        result = self.check_adr(body)

        self.assertEqual(result.returncode, 1)
        self.assertIn("unfilled placeholder: - **[Option]** — [why not]", result.stdout)

    def test_check_fails_empty_tldr_and_bracketed_problem(self):
        body = GOOD_ADR.replace("One sentence. Two sentences.\n", "").replace(
            "## Problem\n\nLine one.", "## Problem\n\n[1–2 paras]"
        )

        result = self.check_adr(body)

        self.assertEqual(result.returncode, 1)
        self.assertIn("`TL;DR` is empty", result.stdout)
        self.assertIn("`Problem` is empty", result.stdout)

    def test_check_accepts_links_inline_code_and_fenced_brackets(self):
        body = GOOD_ADR.replace(
            "## Decision\n\nLine one.\n",
            "## Decision\n\nSee [the doc](https://x.example) and `items[0]`.\n\n```\nx = [1, 2]\n```\n",
        )

        result = self.check_adr(body)

        self.assertEqual(result.returncode, 0, result.stdout)

    def test_check_fails_missing_header_bullets(self):
        for field in ("Status", "Date", "Reversibility"):
            with self.subTest(field=field):
                lines = [line for line in GOOD_ADR.splitlines(keepends=True) if f"**{field}**" not in line]

                result = self.check_adr("".join(lines), "h.md")

                self.assertEqual(result.returncode, 1)
                self.assertIn(f"missing header bullet `- **{field}**", result.stdout)

    def test_check_ignores_heading_inside_fence_and_does_not_reset_the_section(self):
        extra = "".join(f"- extra {n}\n" for n in range(9))
        body = GOOD_ADR.replace("## Decision\n\nLine one.\n", f"## Decision\n\n```\n## Problem\n```\n{extra}")

        result = self.check_adr(body)

        self.assertEqual(result.returncode, 1)
        self.assertIn("`Decision` has 12 lines, cap 8", result.stdout)
        self.assertNotIn("repeats", result.stdout)
        self.assertNotIn("`Problem` is empty", result.stdout)

    def test_check_fails_repeated_heading(self):
        body = GOOD_ADR + "\n## Problem\n\nSecond problem.\n"

        result = self.check_adr(body)

        self.assertEqual(result.returncode, 1)
        self.assertIn("heading `## Problem` repeats line", result.stdout)

    # finish: delete and refusals

    def test_finish_deletes_exact_task_dir(self):
        task_dir, adr = self.make_task_dir_and_draft()

        result = self.run_flow("finish", str(adr), "--task-dir", self.absolute(task_dir))

        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertFalse((self.repo / task_dir).exists())
        self.assertTrue(adr.exists())
        self.assertIn(f"Drafted to {adr}. Adjust?", result.stdout)

    def test_finish_deletes_dir_with_uncommitted_plan_files(self):
        task_dir = self.make_task_dir()
        self.write(f"{task_dir}/05-plan-review-r1.md", "x\n")
        self.write(f"{task_dir}/spec.md", "edited\n")
        adr = self.write(f"{DECISIONS}/a.md", GOOD_ADR)
        self.make_draft_newest(adr)

        result = self.run_flow("finish", str(adr), "--task-dir", self.absolute(task_dir))

        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertFalse((self.repo / task_dir).exists())

    def test_draft_is_current_skips_the_newer_plan_file_check(self):
        task_dir = self.make_task_dir()
        adr = self.write(f"{DECISIONS}/a.md", GOOD_ADR)
        late = self.write(f"{task_dir}/05-plan-review-r2.md", "late\n")
        os.utime(adr, (100, 100))
        os.utime(late, (200, 200))

        result = self.run_flow("finish", str(adr), "--task-dir", self.absolute(task_dir), "--draft-is-current")

        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertFalse((self.repo / task_dir).exists())

    def test_finish_deletes_dir_with_eng_spec_shard_files(self):
        task_dir = self.make_task_dir()
        shapes = (
            "review-shard-A.md",
            "review-shard-B.md",
            "review-shard-seam.md",
            "spec-review-shard-a.md",
            "spec-review-shard-b.md",
            "plan-review-shard-a.md",
            "plan-review-shard-b.md",
            "plan-review-round1.md",
            "01-leak-check.md",
            "04-exploration.md",
            "05-plan-review-r1.md",
            "05-plan-review-r12.md",
            "acceptance-criteria.md",
            "06-backend-plan.md",
            "07-frontend-plan.md",
            "plan.md",
            "review-round1-shard-a.md",
            "review-round12-shard-seam.md",
        )
        for name in shapes:
            self.write(f"{task_dir}/{name}", "x\n")
        adr = self.write(f"{DECISIONS}/a.md", GOOD_ADR)

        result = self.run_flow("finish", str(adr), "--task-dir", self.absolute(task_dir))

        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertFalse((self.repo / task_dir).exists())

    def test_finish_deletes_git_ignored_plan_folder(self):
        self.write(".gitignore", "/docs/plans/\n")
        self.commit_paths("ignore plans", ".gitignore")
        task_dir = f"{PLANS}/LED-5-ignored"
        self.write(f"{task_dir}/plan.md", "# Plan\n")
        adr = self.write(f"{DECISIONS}/LED-5-ignored.md", GOOD_ADR)

        result = self.run_flow("finish", str(adr), "--task-dir", self.absolute(task_dir))

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse((self.repo / task_dir).exists())

    def test_deletes_when_only_one_side_names_a_ticket(self):
        task_dir = self.make_task_dir("fuzzy-filter")
        adr = self.write(f"{DECISIONS}/LED-5-yield-view.md", GOOD_ADR)

        result = self.run_flow("finish", str(adr), "--task-dir", self.absolute(task_dir))

        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertFalse((self.repo / task_dir).exists())

    def test_draft_is_current_never_skips_the_dirty_task_dir_check(self):
        task_dir, adr = self.make_task_dir_and_draft()
        self.commit_paths("adr", DECISIONS)
        review = self.write(f"{task_dir}/05-plan-review-r2.md", "new review\n")

        result = self.run_flow("finish", str(adr), "--task-dir", self.absolute(task_dir), "--draft-is-current")

        self.assertEqual(result.returncode, 2, result.stdout)
        self.assertTrue(review.exists())

    def test_keep_task_dir_deletes_nothing_on_a_clean_task_dir_and_names_it(self):
        task_dir, adr = self.make_task_dir_and_draft()

        result = self.run_flow("finish", str(adr), "--task-dir", self.absolute(task_dir), "--keep-task-dir")

        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn(f"task dir kept: {self.absolute(task_dir)}", result.stdout)
        self.assertTrue((self.repo / task_dir / "spec.md").exists())

    def test_keep_task_dir_does_not_claim_a_missing_relative_or_non_task_dir_path_was_kept(self):
        task_dir, adr = self.make_task_dir_and_draft("a.md")
        for argument in (self.absolute(f"{PLANS}/LED-5-gone"), task_dir, self.absolute(PLANS)):
            with self.subTest(argument=argument):
                result = self.run_flow("finish", str(adr), "--task-dir", argument, "--keep-task-dir")

                self.assertEqual(result.returncode, 0, result.stdout)
                self.assertNotRegex(result.stdout, r"(?<!no )task dir kept")
                self.assertIn(f"no task dir kept: {argument} is not a task dir", result.stdout)

    def test_keep_task_dir_without_a_task_dir_says_none_was_passed(self):
        adr = self.write(f"{DECISIONS}/a.md", GOOD_ADR)

        result = self.run_flow("finish", str(adr), "--keep-task-dir")

        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("no task dir passed", result.stdout)
        self.assertNotIn("task dir kept", result.stdout)

    def test_keep_task_dir_fails_when_the_draft_lives_inside_the_task_dir(self):
        task_dir = self.make_task_dir()
        adr = self.write(f"{task_dir}/05-adr.md", GOOD_ADR)

        result = self.run_flow("finish", str(adr), "--task-dir", self.absolute(task_dir), "--keep-task-dir")

        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("FAIL the draft lives inside the task dir; move it to the prep target", result.stdout)
        self.assertNotIn("task dir kept", result.stdout)

    def test_keep_task_dir_with_a_non_task_dir_or_an_empty_value_keeps_nothing(self):
        self.make_task_dir()
        adr = self.write(f"{DECISIONS}/a.md", GOOD_ADR)
        cases = [(self.absolute("docs"), "no task dir kept"), ("", "no task dir kept: --task-dir is empty")]
        for argument, expected in cases:
            with self.subTest(argument=argument):
                result = self.run_flow("finish", str(adr), "--task-dir", argument, "--keep-task-dir")

                self.assertEqual(result.returncode, 0, result.stdout)
                self.assertIn(expected, result.stdout)

    def test_a_draft_inside_the_task_dir_is_refused_without_offering_the_keep_flag(self):
        task_dir = self.make_task_dir()
        adr = self.write(f"{task_dir}/05-adr.md", GOOD_ADR)

        result = self.run_flow("finish", str(adr), "--task-dir", self.absolute(task_dir))

        self.assertEqual(result.returncode, 2, result.stdout)
        self.assertIn("REFUSED delete: the draft lives inside the task dir", result.stdout)
        self.assertNotIn("--keep-task-dir", result.stdout)
        self.assertTrue((self.repo / task_dir / "spec.md").exists())

    def test_both_flags_on_a_clean_deletable_dir_leave_it_in_place(self):
        task_dir, adr = self.make_task_dir_and_draft()

        result = self.run_flow(
            "finish", str(adr), "--task-dir", self.absolute(task_dir), "--draft-is-current", "--keep-task-dir"
        )

        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertTrue((self.repo / task_dir / "spec.md").exists())
        self.assertIn("task dir kept", result.stdout)

    def test_keep_task_dir_skips_every_task_dir_refusal(self):
        task_dir = self.make_task_dir()
        self.write(f"{task_dir}/notes.md", "user note\n")
        self.write(f"{task_dir}/05-plan-review-r2.md", "staged\n")
        self.git("add", f"{task_dir}/05-plan-review-r2.md")
        adr = self.write(f"{DECISIONS}/LED-9-other.md", GOOD_ADR)
        refused = self.run_flow("finish", str(adr), "--task-dir", self.absolute(task_dir))
        self.assertEqual(refused.returncode, 2, refused.stdout)
        self.assertIn("--keep-task-dir", refused.stdout)

        result = self.run_flow("finish", str(adr), "--task-dir", self.absolute(task_dir), "--keep-task-dir")

        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertTrue((self.repo / task_dir / "notes.md").exists())
        self.assertTrue((self.repo / task_dir / "05-plan-review-r2.md").exists())

    def test_keep_task_dir_skips_the_committed_draft_order_refusal(self):
        adr = self.write(f"{DECISIONS}/LED-5-yield-view.md", GOOD_ADR)
        self.commit_paths("old adr", DECISIONS, at="2020-01-01T00:00:00Z")
        task_dir = self.make_task_dir()

        result = self.run_flow("finish", str(adr), "--task-dir", self.absolute(task_dir), "--keep-task-dir")

        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertTrue((self.repo / task_dir / "spec.md").exists())

    def test_keep_task_dir_still_fails_a_bad_draft(self):
        task_dir = self.make_task_dir()
        adr = self.write(f"{DECISIONS}/LED-5-yield-view.md", GOOD_ADR.replace("## Decision", "## Decide"))

        result = self.run_flow("finish", str(adr), "--task-dir", self.absolute(task_dir), "--keep-task-dir")

        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("FAIL", result.stdout)
        self.assertTrue((self.repo / task_dir / "spec.md").exists())

    def test_draft_is_current_deletes_when_the_new_draft_was_committed_before_the_task_dir(self):
        adr = self.write(f"{DECISIONS}/LED-5-yield-view.md", GOOD_ADR)
        self.commit_paths("adr", DECISIONS)
        task_dir = self.make_task_dir()

        refused = self.run_flow("finish", str(adr), "--task-dir", self.absolute(task_dir))
        self.assertEqual(refused.returncode, 2, refused.stdout)
        self.assertIn("--draft-is-current", refused.stdout)
        self.assertTrue((self.repo / task_dir).exists())

        result = self.run_flow("finish", str(adr), "--task-dir", self.absolute(task_dir), "--draft-is-current")

        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertFalse((self.repo / task_dir).exists())

    def test_deletes_when_the_draft_was_committed_together_with_the_task_dir_files(self):
        task_dir = self.make_task_dir(commit=False)
        adr = self.write(f"{DECISIONS}/LED-5-yield-view.md", GOOD_ADR)
        self.git("add", PLANS)

        staged = self.run_flow("finish", str(adr), "--task-dir", self.absolute(task_dir))
        self.assertEqual(staged.returncode, 2, staged.stdout)
        self.assertIn("STOP: staged entries", staged.stdout)
        self.commit_paths("plan and adr", DECISIONS)

        result = self.run_flow("finish", str(adr), "--task-dir", self.absolute(task_dir))

        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertFalse((self.repo / task_dir).exists())

    def test_deletes_when_the_committed_draft_is_newer_than_the_task_dir(self):
        task_dir, adr = self.make_task_dir_and_draft()
        self.commit_paths("adr", DECISIONS, at="2099-01-01T00:00:00Z")

        result = self.run_flow("finish", str(adr), "--task-dir", self.absolute(task_dir))

        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertFalse((self.repo / task_dir).exists())

    def test_deletes_when_the_committed_draft_has_new_edits(self):
        task_dir, adr = self.make_task_dir_and_draft()
        self.commit_paths("old adr", DECISIONS)
        self.write(f"{DECISIONS}/LED-5-yield-view.md", GOOD_ADR + "\n- edited\n")

        result = self.run_flow("finish", str(adr), "--task-dir", self.absolute(task_dir))

        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertFalse((self.repo / task_dir).exists())

    def test_refusal_for_a_missing_dir_does_not_claim_it_was_kept(self):
        adr = self.write(f"{DECISIONS}/a.md", GOOD_ADR)

        result = self.run_flow("finish", str(adr), "--task-dir", self.absolute(f"{PLANS}/LED-5-gone"))

        self.assertEqual(result.returncode, 2)
        self.assertNotIn("Task dir kept", result.stdout)
        self.assertIn("Nothing was deleted", result.stdout)

    def test_refusal_for_an_existing_dir_says_it_was_kept_and_offers_the_keep_flag(self):
        task_dir = self.make_task_dir()
        self.write(f"{task_dir}/notes.txt", "mine\n")
        adr = self.write(f"{DECISIONS}/a.md", GOOD_ADR)

        result = self.run_flow("finish", str(adr), "--task-dir", self.absolute(task_dir))

        self.assertIn("Task dir kept", result.stdout)
        self.assertIn("rerun finish with --keep-task-dir", result.stdout)

    def test_a_path_refusal_asks_for_the_prep_path_and_does_not_offer_the_keep_flag(self):
        task_dir, adr = self.make_task_dir_and_draft("a.md")
        for argument in (task_dir, "", self.absolute(DECISIONS), self.absolute(f"{PLANS}/LED-5-gone")):
            with self.subTest(argument=argument):
                result = self.run_flow("finish", str(adr), "--task-dir", argument)

                self.assertEqual(result.returncode, 2, result.stdout)
                self.assertNotIn("--keep-task-dir", result.stdout)
                self.assertIn("Pass the absolute task dir printed by prep, or omit --task-dir.", result.stdout)

    def test_finish_tells_the_model_to_recheck_after_the_users_edits(self):
        adr = self.write(f"{DECISIONS}/a.md", GOOD_ADR)

        result = self.run_flow("finish", str(adr))

        self.assertIn("adr_flow.py check <path>", result.stdout)

    def test_finish_without_task_dir_deletes_nothing(self):
        task_dir, adr = self.make_task_dir_and_draft("a.md")

        result = self.run_flow("finish", str(adr))

        self.assertEqual(result.returncode, 0)
        self.assertTrue((self.repo / task_dir).exists())

    def test_failed_check_keeps_task_dir(self):
        task_dir = self.make_task_dir()
        adr = self.write(f"{DECISIONS}/bad.md", GOOD_ADR.replace("- valid while single-region\n", ""))

        result = self.run_flow("finish", str(adr), "--task-dir", self.absolute(task_dir))

        self.assertEqual(result.returncode, 1)
        self.assertIn("Nothing deleted", result.stdout)
        self.assertTrue((self.repo / task_dir / "spec.md").exists())

    def test_failed_check_still_prints_notes(self):
        task_dir = self.make_task_dir()
        long_body = GOOD_ADR.replace("- valid while single-region\n", "") + "".join(f"- more {n}\n" for n in range(90))
        adr = self.write(f"{DECISIONS}/long.md", long_body)

        result = self.run_flow("finish", str(adr), "--task-dir", self.absolute(task_dir))

        self.assertEqual(result.returncode, 1)
        self.assertIn("note:", result.stdout)


if __name__ == "__main__":
    unittest.main()
