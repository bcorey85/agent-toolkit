"""Tests for the run notes phase_start.py writes: the note flags and the note taken from the /code launch.
Set PHASE_START_SCRIPT to run against another copy."""

import json
import subprocess
import sys
import unittest

from phase_start_test_support import PHASE_START, PhaseStartFixture, git


class PhaseStartNotesTest(PhaseStartFixture):
    def test_fresh_run_refuses_to_dispatch_with_the_previous_runs_instructions(self):
        folder = self.repo / ".git/code-phase"
        folder.mkdir()
        notes = folder / "run-notes.txt"
        notes.write_text("Only change the invoice totals.\n")
        (folder / "run-notes.prev.txt").mkdir()

        result = self.phase_start_with("--new-run")

        self.assertNotEqual(0, result.returncode)
        self.assertEqual("Only change the invoice totals.\n", notes.read_text())

    def test_note_flags_write_on_new_run_and_append_verbatim_on_resume(self):
        first_note = "Preserve the label.\n  Keep  two spaces; “unset”"
        second_note = "Keep archived rows unchanged."
        first = subprocess.run(
            [sys.executable, str(PHASE_START), "--new-run", "--note-stdin"],
            cwd=self.repo,
            input=first_note,
            capture_output=True,
            text=True,
        )
        self.assertEqual(0, first.returncode, first.stderr)

        resumed = self.phase_start_with("--resume", "--note", second_note)
        self.assertEqual(0, resumed.returncode, resumed.stderr)

        notes = self.repo / ".git/code-phase/run-notes.txt"
        self.assertEqual(f"{first_note}\n{second_note}\n", notes.read_text(encoding="utf-8"))

    def test_note_from_launch_writes_the_callers_bytes_after_the_plan_and_phase(self):
        notes_span = "Keep the  rate-source label as “source”; do not rename it."
        launch_args = f"+fast {self.repo}/docs/plans/p.md 2 {notes_span}"
        launch = {
            "type": "assistant",
            "cwd": str(self.repo),
            "message": {
                "content": [{"type": "tool_use", "name": "Skill", "input": {"skill": "code", "args": launch_args}}]
            },
        }
        transcript = self.config_dir / "projects" / "proj" / "test-session.jsonl"
        transcript.parent.mkdir(parents=True)
        older_launch = {
            "type": "assistant",
            "cwd": str(self.repo),
            "message": {
                "content": [
                    {
                        "type": "tool_use",
                        "name": "Skill",
                        "input": {"skill": "code", "args": f"{self.repo}/docs/plans/old.md 1 Older launch note."},
                    }
                ]
            },
        }
        records = [older_launch, launch]
        lines = [json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n" for record in records]
        transcript.write_text("".join(lines), encoding="utf-8")

        result = self.phase_start_with("--new-run", "--note-from-launch")

        self.assertEqual(0, result.returncode, result.stderr)
        notes = self.repo / ".git/code-phase/run-notes.txt"
        self.assertEqual(notes_span + "\n", notes.read_text(encoding="utf-8"))

    def write_session_transcript(self, records):
        transcript = self.config_dir / "projects" / "proj" / "test-session.jsonl"
        transcript.parent.mkdir(parents=True, exist_ok=True)
        lines = [json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n" for record in records]
        transcript.write_text("".join(lines), encoding="utf-8")

    def skill_launch_record(self, args):
        block = {"type": "tool_use", "name": "Skill", "input": {"skill": "code", "args": args}}
        return {"type": "assistant", "cwd": str(self.repo), "message": {"content": [block]}}

    def test_the_next_phase_waits_until_the_user_answers_the_stop(self):
        plan = str(self.repo / "docs/plans/p.md")
        launch = {"type": "user", "timestamp": "2026-01-01T00:00:00.000Z", "message": {"content": "start phase 1"}}
        self.write_session_transcript([launch])
        started = self.phase_start_with("--new-run", "--phase", plan, "1")
        self.assertEqual(0, started.returncode, started.stderr)
        stop = self.repo / ".git/code-phase/stop.md"
        stop.write_text("Phase 1 is done.\n", encoding="utf-8")

        unanswered = self.phase_start_with("--resume", "--phase", plan, "2")

        self.assertNotEqual(0, unanswered.returncode)
        self.assertTrue(stop.is_file())

        reply = {"type": "user", "timestamp": "2099-01-01T00:00:00.000Z", "message": {"content": "go on"}}
        self.write_session_transcript([launch, reply])
        answered = self.phase_start_with("--resume", "--phase", plan, "2")
        self.assertEqual(0, answered.returncode, answered.stderr)

    def test_the_next_phase_waits_for_the_stop_of_the_phase_before_it(self):
        plan = str(self.repo / "docs/plans/p.md")
        question = {
            "type": "user",
            "timestamp": "2099-01-01T00:00:00.000Z",
            "message": {"content": "how is it going?"},
        }
        self.write_session_transcript([question])
        started = self.phase_start_with("--new-run", "--phase", plan, "1")
        self.assertEqual(0, started.returncode, started.stderr)

        unstopped = self.phase_start_with("--phase", plan, "2")

        self.assertNotEqual(0, unstopped.returncode)
        (self.repo / ".git/code-phase/stop.md").write_text("Phase 1 is done.\n", encoding="utf-8")
        stopped = self.phase_start_with("--phase", plan, "2")
        self.assertEqual(0, stopped.returncode, stopped.stderr)

    def test_note_from_launch_reads_a_typed_code_launch_newer_than_a_skill_launch(self):
        older = self.skill_launch_record(f"{self.repo}/docs/plans/old.md 1 Older launch note.")
        typed_text = (
            f"<command-name>/code</command-name><command-args>{self.repo}/docs/plans/p.md 2 Keep  “x”</command-args>"
        )
        typed = {"type": "user", "cwd": str(self.repo), "message": {"content": typed_text}}
        self.write_session_transcript([older, typed])

        result = self.phase_start_with("--new-run", "--note-from-launch")

        self.assertEqual(0, result.returncode, result.stderr)
        notes = self.repo / ".git/code-phase/run-notes.txt"
        self.assertEqual("Keep  “x”\n", notes.read_text(encoding="utf-8"))

    def test_note_from_launch_on_a_resume_drops_the_resume_word_plan_and_phase(self):
        self.phase_start()
        launch = self.skill_launch_record(f"resume {self.repo}/docs/plans/p.md 2 Rename the column.")
        self.write_session_transcript([launch])

        result = self.phase_start_with("--resume", "--note-from-launch")

        self.assertEqual(0, result.returncode, result.stderr)
        notes = (self.repo / ".git/code-phase/run-notes.txt").read_text(encoding="utf-8")
        self.assertTrue(notes.endswith("Rename the column.\n"))
        self.assertNotIn("p.md", notes)

    def test_note_from_launch_on_a_resume_with_no_path_keeps_the_whole_feedback(self):
        self.phase_start()
        feedback = "use the old  API “v1”"
        self.write_session_transcript([self.skill_launch_record(f"resume {feedback}")])

        result = self.phase_start_with("--resume", "--note-from-launch")

        self.assertEqual(0, result.returncode, result.stderr)
        notes = (self.repo / ".git/code-phase/run-notes.txt").read_text(encoding="utf-8")
        self.assertTrue(notes.endswith(feedback + "\n"))

    def test_note_from_launch_for_another_repo_refuses_and_leaves_the_run_untouched(self):
        self.phase_start()
        run_folder = self.repo / ".git/code-phase"
        notes = run_folder / "run-notes.txt"
        notes.write_text("prior notes\n", encoding="utf-8")
        start_before = (run_folder / "start.json").read_text(encoding="utf-8")
        outside = self.home / "other-repo/docs/plans/p.md"
        self.write_session_transcript([self.skill_launch_record(f"{outside} 1 Foreign note.")])

        result = self.phase_start_with("--new-run", "--note-from-launch")

        self.assertNotEqual(0, result.returncode)
        self.assertEqual("prior notes\n", notes.read_text(encoding="utf-8"))
        self.assertEqual(start_before, (run_folder / "start.json").read_text(encoding="utf-8"))
        self.assertFalse((run_folder / "run-notes.prev.txt").exists())

    def test_resume_after_an_unstarted_fresh_launch_sets_older_run_notes_aside(self):
        plan_ref = f"{self.repo}/docs/plans/p.md"
        launch_1 = self.skill_launch_record(f"{plan_ref} 1 Old run note.")
        self.write_session_transcript([launch_1])
        started = self.phase_start_with("--new-run", "--note-from-launch")
        self.assertEqual(0, started.returncode, started.stderr)
        run_folder = self.repo / ".git/code-phase"
        self.assertEqual("Old run note.\n", (run_folder / "run-notes.txt").read_text(encoding="utf-8"))

        launch_2 = self.skill_launch_record(f"{plan_ref} 1 Fresh launch stopped before start.")
        launch_3 = self.skill_launch_record(f"resume {plan_ref} 1 New resume note.")
        self.write_session_transcript([launch_1, launch_2, launch_3])
        resumed = self.phase_start_with("--resume", "--note-from-launch")
        self.assertEqual(0, resumed.returncode, resumed.stderr)
        self.assertEqual("Old run note.\n", (run_folder / "run-notes.prev.txt").read_text(encoding="utf-8"))
        self.assertEqual("New resume note.\n", (run_folder / "run-notes.txt").read_text(encoding="utf-8"))

        launch_4 = self.skill_launch_record(f"resume {plan_ref} 1 Second resume note.")
        self.write_session_transcript([launch_1, launch_2, launch_3, launch_4])
        resumed_again = self.phase_start_with("--resume", "--note-from-launch")
        self.assertEqual(0, resumed_again.returncode, resumed_again.stderr)
        self.assertEqual(
            "New resume note.\nSecond resume note.\n", (run_folder / "run-notes.txt").read_text(encoding="utf-8")
        )

    def test_resume_with_no_start_record_sets_an_earlier_runs_notes_aside(self):
        stale_text = "Use the copper tariff memo from prior intake."
        new_feedback = "Rename the export column."
        run_folder = self.repo / ".git/code-phase"
        run_folder.mkdir()
        (run_folder / "run-notes.txt").write_text(stale_text + "\n", encoding="utf-8")
        (run_folder / "run-notes.id").write_text("earlier-run\n", encoding="utf-8")

        result = self.phase_start_with("--resume", "--note", new_feedback)

        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual(new_feedback + "\n", (run_folder / "run-notes.txt").read_text(encoding="utf-8"))
        self.assertEqual(stale_text + "\n", (run_folder / "run-notes.prev.txt").read_text(encoding="utf-8"))

    def test_resume_across_two_phases_keeps_run_notes(self):
        plan_dir = self.repo / "docs/plans/two-phase"
        plan_dir.mkdir(parents=True)
        plan = plan_dir / "plan.md"
        plan_template = (
            "# Plan\n\n## Phase Status\n\n"
            "- [{mark1}] Phase 1: First (risk: low)\n"
            "- [ ] Phase 2: Second (risk: low)\n\n"
            "## Phase 1: First\n\nDo first.\n\n"
            "## Phase 2: Second\n\nDo second.\n"
        )
        plan.write_text(plan_template.format(mark1=" "), encoding="utf-8")
        git(self.repo, "add", "docs")
        git(self.repo, "commit", "-q", "-m", "add plan")

        note_1 = "Keep  double spaces; “phase-one”"
        # The user answers the stop of phase 1.
        go = {"type": "user", "timestamp": "2099-01-01T00:00:00.000Z", "message": {"content": "go"}}
        note_2 = "Carry into phase two."
        launch_1 = self.skill_launch_record(f"{plan} 1 {note_1}")
        self.write_session_transcript([launch_1])
        started = self.phase_start_with("--new-run", "--phase", str(plan), "1", "--note-from-launch")
        self.assertEqual(0, started.returncode, started.stderr)

        plan.write_text(plan_template.format(mark1="x"), encoding="utf-8")
        git(self.repo, "add", "docs")
        git(self.repo, "commit", "-q", "-m", "tick phase 1")

        (self.repo / ".git/code-phase/stop.md").write_text("Phase 1 is done.\n", encoding="utf-8")
        launch_2 = self.skill_launch_record(f"resume {plan} 2 {note_2}")
        self.write_session_transcript([launch_1, go, launch_2])
        resumed = self.phase_start_with("--resume", "--phase", str(plan), "2", "--note-from-launch")
        self.assertEqual(0, resumed.returncode, resumed.stderr)

        run_folder = self.repo / ".git/code-phase"
        expected_notes = f"{note_1}\n{note_2}\n"
        self.assertEqual(expected_notes, (run_folder / "run-notes.txt").read_text(encoding="utf-8"))
        start_record = json.loads((run_folder / "start.json").read_text(encoding="utf-8"))
        self.assertEqual(str(plan.resolve()), start_record["plan"])
        self.assertEqual("test-session", start_record["launch"]["session_id"])

    def test_resume_for_another_plan_sets_older_plan_notes_aside(self):
        plan_dir = self.repo / "docs/plans"
        plan_dir.mkdir(parents=True)
        plan_a = plan_dir / "planA.md"
        plan_b = plan_dir / "planB.md"
        plan_a.write_text("# Plan A\n")
        plan_b.write_text("# Plan B\n")
        run_folder = self.repo / ".git/code-phase"

        first = self.phase_start_with("--new-run", "--phase", str(plan_a), "1", "--note", "Plan A only")
        self.assertEqual(0, first.returncode, first.stderr)
        self.assertEqual("Plan A only\n", (run_folder / "run-notes.txt").read_text(encoding="utf-8"))

        second = self.phase_start_with("--resume", "--phase", str(plan_b), "1", "--note", "Plan B note")
        self.assertEqual(0, second.returncode, second.stderr)
        self.assertEqual("Plan A only\n", (run_folder / "run-notes.prev.txt").read_text(encoding="utf-8"))
        self.assertEqual("Plan B note\n", (run_folder / "run-notes.txt").read_text(encoding="utf-8"))

        # Folder -> file resume for the same plan keeps run notes intact.
        folder_plan_dir = plan_dir / "folder-task"
        folder_plan_dir.mkdir()
        folder_plan_file = folder_plan_dir / "plan.md"
        folder_plan_file.write_text("# Folder plan\n")
        started_folder = self.phase_start_with("--new-run", "--phase", str(folder_plan_dir), "1", "--note", "Dir note")
        self.assertEqual(0, started_folder.returncode, started_folder.stderr)
        resumed_file = self.phase_start_with("--resume", "--phase", str(folder_plan_file), "1", "--note", "File note")
        self.assertEqual(0, resumed_file.returncode, resumed_file.stderr)
        self.assertEqual("Dir note\nFile note\n", (run_folder / "run-notes.txt").read_text(encoding="utf-8"))

        (run_folder / "stop.md").write_text("Phase 1 is done.\n", encoding="utf-8")
        # New run without --phase, then --resume binds planA, then --resume on planB sets planA's notes aside.
        no_phase_start = self.phase_start_with("--new-run", "--note", "Initial note")
        self.assertEqual(0, no_phase_start.returncode, no_phase_start.stderr)
        bound_a = self.phase_start_with("--resume", "--phase", str(plan_a), "1", "--note", "Bound A note")
        self.assertEqual(0, bound_a.returncode, bound_a.stderr)
        self.assertEqual("Initial note\nBound A note\n", (run_folder / "run-notes.txt").read_text(encoding="utf-8"))
        switched_b = self.phase_start_with("--resume", "--phase", str(plan_b), "1", "--note", "Switched B note")
        self.assertEqual(0, switched_b.returncode, switched_b.stderr)
        self.assertEqual(
            "Initial note\nBound A note\n", (run_folder / "run-notes.prev.txt").read_text(encoding="utf-8")
        )
        self.assertEqual("Switched B note\n", (run_folder / "run-notes.txt").read_text(encoding="utf-8"))

    def test_resume_after_a_repeat_stop_goes_on_for_new_feedback_only(self):
        run_folder = self.repo / ".git/code-phase"
        stop = run_folder / "stop.md"
        notes = run_folder / "run-notes.txt"
        repeat_stop = "Repeat stop: rule the ask\nTo go on: /code resume <ruling>\n"
        self.phase_start_with("--new-run", "--note", "Original brief.")
        stop.write_text(repeat_stop)
        self.phase_start_with("--resume")

        stop.write_text(repeat_stop)
        fresh = self.phase_start_with("--resume", "--note", "Drop the column.")
        self.assertEqual(0, fresh.returncode, fresh.stdout + fresh.stderr)
        self.assertEqual("Original brief.\nDrop the column.\n", notes.read_text())

        stop.write_text(repeat_stop)
        repeated = self.phase_start_with("--resume", "--note", "Drop the column.")
        self.assertEqual(3, repeated.returncode, repeated.stdout + repeated.stderr)
        self.assertTrue(stop.is_file())
        self.assertEqual("Original brief.\nDrop the column.\n", notes.read_text())


if __name__ == "__main__":
    unittest.main()
