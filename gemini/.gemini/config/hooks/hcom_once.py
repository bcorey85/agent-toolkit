"""Agy 1.5 persists ephemeralMessage. Run hcom's startup hook once per binding."""

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path


def main():
    process = os.environ.get("HCOM_PROCESS_ID")
    if not process:  # Plain agy also loads these hooks.
        return

    payload = sys.stdin.buffer.read()
    event = json.loads(payload)
    # SessionStart covers new chats. hcom 0.7.31 also requires PreInvocation,
    # which handles resumes in a new process without repeating every tool round.
    scratch = Path(event["artifactDirectoryPath"]) / "scratch"
    key = hashlib.sha256(f"{process}:{event['conversationId']}".encode()).hexdigest()
    marker = scratch / f".hcom-{key}"
    if marker.is_file():
        return

    result = subprocess.run(
        ["hcom", sys.argv[1]],
        input=payload,
        stdout=subprocess.PIPE,
        env={**os.environ, "ANTIGRAVITY_AGENT": "1"},
        check=True,
    )
    if result.stdout:
        sys.stdout.buffer.write(result.stdout)
        if json.loads(result.stdout).get("injectSteps"):
            scratch.mkdir(exist_ok=True)
            marker.touch(exist_ok=False)


if __name__ == "__main__":
    main()
