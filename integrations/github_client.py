import os
import subprocess
from dotenv import load_dotenv
from typing import Optional

load_dotenv()

class GitHubClient:
    """
    Handles git operations for Streamlit with PAT authentication.
    """

    def __init__(self, repo_path: str):
        self.repo_path = repo_path
        self.github_token = os.getenv("GITHUB_TOKEN")
        self.repo_owner = os.getenv("GITHUB_REPO_OWNER")
        self.repo_name = os.getenv("GITHUB_REPO_NAME")

        if not self.github_token:
            raise RuntimeError("GITHUB_TOKEN not set")

    # ---------------------------
    # Internal command runner
    # ---------------------------
    def _run(self, cmd: list[str]) -> str:
        result = subprocess.run(
            cmd,
            cwd=self.repo_path,
            capture_output=True,
            text=True
        )
        if result.returncode != 0:
            raise RuntimeError(result.stderr)
        return result.stdout.strip()

    # ---------------------------
    # Git operations
    # ---------------------------
    def create_branch(self, branch_name: str):
        # 1️⃣ Ensure main is checked out
        self._run(["git", "checkout", "main"])

        # 2️⃣ Sync main with origin
        self._run(["git", "pull", "origin", "main"])

        # 3️⃣ Create and switch to new branch
        self._run(["git", "checkout", "-B", branch_name])

    def commit_all(self, message: str):
        self._run(["git", "add", "."])
        self._run(["git", "commit", "-m", message])

    def push(self, branch_name: str):
        auth_url = (
            f"https://{self.github_token}@github.com/"
            f"{self.repo_owner}/{self.repo_name}.git"
        )

        self._run([
            "git", "push", auth_url, branch_name
        ])
