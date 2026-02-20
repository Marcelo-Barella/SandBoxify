from pathlib import Path
import subprocess

from sandboxify.errors import GitOperationError


def clone_branch(remote: str, branch: str, destination: Path) -> None:
    result = subprocess.run(
        [
            "git",
            "clone",
            "--single-branch",
            "--branch",
            branch,
            remote,
            str(destination),
        ],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        message = result.stderr.strip() or result.stdout.strip() or "git clone failed"
        raise GitOperationError(message)
