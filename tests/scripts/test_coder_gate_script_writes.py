#!/usr/bin/env python3
"""Tests for coder_gate.py bash-hook inspection of saved and same-call Python scratch scripts."""

import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

from coder_gate_test_support import GATE_SCRIPT


class CoderGateScriptWriteTests(unittest.TestCase):
    def setUp(self):
        temp_directory = tempfile.TemporaryDirectory()
        self.addCleanup(temp_directory.cleanup)
        self.project = pathlib.Path(temp_directory.name).resolve()
        subprocess.run(["git", "init", "-q", str(self.project)], check=True)

    def test_the_bash_hook_inspects_saved_and_same_call_python_scratch_scripts(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        scratch_dir = pathlib.Path(scratch.name).resolve()
        other_scratch = tempfile.TemporaryDirectory()
        self.addCleanup(other_scratch.cleanup)
        other_dir = pathlib.Path(other_scratch.name).resolve()

        (scratch_dir / "edit.py").write_text("open('src/app.py', 'w').write('x')\n")
        (scratch_dir / "read.py").write_text("print(open('src/app.py', 'r').read())\n")
        (scratch_dir / "part.py").write_text("p = 'src/app.py'\n")
        (other_dir / "edit.py").write_text("print('other read-only')\n")
        (self.project / "scripts").mkdir(parents=True, exist_ok=True)
        (self.project / "scripts" / "tool.py").write_text("open('src/app.py', 'w').write('x')\n")

        s = str(scratch_dir)
        o = str(other_dir)
        writes = {
            f"python3 -I {s}/edit.py": "src/app.py",
            f"python3 < {s}/edit.py": "src/app.py",
            f"S={s}; cat > $S/new.py <<'EOF'\nopen('src/app.py', 'w').write('x')\nEOF\npython3 -I $S/new.py": (
                "src/app.py"
            ),
            f"cat <<'EOF' > {s}/new.py\nopen('src/app.py', 'w').write('x')\nEOF\npython3 {s}/new.py": "src/app.py",
            f"cat > {s}/new.py <<'EOF' && python3 -I {s}/new.py\nopen('src/app.py', 'w').write('x')\nEOF": "src/app.py",
            f"cat >> {s}/part.py <<'EOF'\nopen(p, 'w').write('x')\nEOF\npython3 {s}/part.py": "src/app.py",
            f"tee {s}/new.py <<'EOF'\nopen('src/app.py', 'w').write('x')\nEOF\npython3 {s}/new.py": "src/app.py",
            f"cat <<'EOF' | tee {s}/new.py\nopen('src/app.py', 'w').write('x')\nEOF\npython3 {s}/new.py": "src/app.py",
            f"F=src/app.py; cat > {s}/new.py <<EOF\nopen('$F', 'w').write('x')\nEOF\npython3 {s}/new.py": "src/app.py",
            (
                f"cat > {s}/new.py <<-EOF\n\tp = 'src/app.py'\n\topen(p, 'w').write('x')\nEOF\npython3 {s}/new.py"
            ): "src/app.py",
            (
                f"if true; then cat > {s}/new.py <<'EOF'\nopen('src/app.py', 'w')\nEOF\n"
                f"else cat > {s}/new.py <<'EOF'\nprint(1)\nEOF\nfi\npython3 {s}/new.py"
            ): "src/app.py",
            f"cp {s}/edit.py {s}/copied.py && python3 {s}/copied.py": "src/app.py",
            f"cat > {s}/read.py <<'EOF'\nopen('src/app.py', 'w')\nEOF\npython3 {s}/read.py": "src/app.py",
        }
        allowed = [
            f"python3 -I {s}/read.py",
            "python3 scripts/tool.py",
            f"cat > {s}/new.py <<'EOF'\nprint(open('src/app.py').read())\nEOF\npython3 -I {s}/new.py",
            f"cat > {s}/edit.py <<'EOF'\nprint(1)\nEOF\npython3 {s}/edit.py",
            f"printf 'print(1)\\n' > {s}/edit.py && python3 {s}/edit.py",
            f"python3 {s}/read.py && cat > {s}/read.py <<'EOF'\nopen('src/app.py', 'w')\nEOF",
            f"S={s}; cat > $S/ed.py <<'EOF'\nopen('src/app.py', 'w')\nEOF\nS={o}; python3 $S/edit.py",
            (
                f"cat > {s}/new.py <<'EOF'\nopen('src/app.py', 'w')\nEOF\n"
                f"cat > {s}/new.py <<'EOF'\nprint(1)\nEOF\npython3 {s}/new.py"
            ),
        ]
        environment = {**os.environ, "CLAUDE_TOOLKIT_TELEMETRY": "0"}
        for command, written_path in [*writes.items(), *((command, None) for command in allowed)]:
            event = {"agent_type": "coder", "cwd": str(self.project), "tool_input": {"command": command}}
            done = subprocess.run(
                [sys.executable, "-B", str(GATE_SCRIPT), "bash-hook"],
                input=json.dumps(event),
                env=environment,
                capture_output=True,
                text=True,
            )
            with self.subTest(command=command):
                self.assertEqual(0, done.returncode, done.stderr)
                if written_path is None:
                    self.assertEqual("", done.stdout)
                    continue
                decision = json.loads(done.stdout)["hookSpecificOutput"]
                self.assertEqual("deny", decision["permissionDecision"])
                self.assertIn(written_path, decision["permissionDecisionReason"])


if __name__ == "__main__":
    unittest.main()
