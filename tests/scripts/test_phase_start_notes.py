"""Tests for the run notes phase_start.py writes: the note flags and the note taken from the /code launch.
Set PHASE_START_SCRIPT to run against another copy."""

import json
import subprocess
import sys
import unittest

from phase_start_test_support import PHASE_START, PhaseStartFixture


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


if __name__ == "__main__":
    unittest.main()
