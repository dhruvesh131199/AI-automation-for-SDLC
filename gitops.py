"""GitOps helpers (scaffold).

This module contains safe, easily-replaced stubs for creating branches and PRs.
- To enable real PR creation use PyGithub or GitHub CLI and secure tokens.
"""
import os
import subprocess
from typing import Dict

GIT_TOKEN = os.getenv('GIT_TOKEN')


def create_branch(branch_name: str, repo_path: str) -> bool:
    print(f"[gitops] (stub) create branch {branch_name} in {repo_path}")
    # Example of how to run real commands (commented out):
    # subprocess.run(['git', 'checkout', '-b', branch_name], cwd=repo_path)
    return True


def commit_and_push(branch_name: str, repo_path: str, message: str) -> bool:
    print(f"[gitops] (stub) commit + push to {branch_name} with message: {message}")
    return True


def create_pull_request(branch_name: str, title: str, body: str, repo_full_name: str) -> str:
    print(f"[gitops] (stub) create PR {title} from {branch_name} against main of {repo_full_name}")
    # Return a fake PR URL
    return f"https://example.com/{repo_full_name}/pull/42"
