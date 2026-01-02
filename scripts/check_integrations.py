#!/usr/bin/env python3
"""
Quick integration checker for Jira and GitHub
- Reads .env
- Verifies required env vars exist
- Attempts lightweight connectivity checks
"""
from __future__ import annotations
import os
import sys
import base64
import requests

try:
    from github import Github
except Exception:
    Github = None  # type: ignore

try:
    from dotenv import load_dotenv
except Exception:
    def load_dotenv(*args, **kwargs):
        pass


def status(label: str, ok: bool, detail: str = ""):
    prefix = "[OK]" if ok else "[X ]"
    line = f"{prefix} {label}"
    if detail:
        line += f" — {detail}"
    print(line)


def check_env():
    load_dotenv()

    # Jira vars (support both naming styles used in repo)
    jira_url = os.getenv("JIRA_URL") or os.getenv("JIRA_SERVER")
    jira_email = os.getenv("JIRA_EMAIL") or os.getenv("REVIEWER_EMAIL")
    jira_token = os.getenv("JIRA_API_TOKEN")
    jira_project = os.getenv("JIRA_PROJECT_KEY")

    # GitHub vars (support both token names)
    gh_token = os.getenv("GITHUB_TOKEN") or os.getenv("GITHUB_PAT")
    gh_owner = os.getenv("GITHUB_REPO_OWNER")
    gh_name = os.getenv("GITHUB_REPO_NAME")

    print("\n=== Environment presence checks ===")
    status("Jira URL", bool(jira_url), jira_url or "missing")
    status("Jira Email", bool(jira_email), jira_email or "missing")
    status("Jira API Token", bool(jira_token), "set" if jira_token else "missing")
    status("Jira Project Key", bool(jira_project), jira_project or "missing")

    status("GitHub Token", bool(gh_token), "set" if gh_token else "missing")
    status("GitHub Repo Owner", bool(gh_owner), gh_owner or "missing")
    status("GitHub Repo Name", bool(gh_name), gh_name or "missing")

    print("\n=== Connectivity checks (optional) ===")

    # Jira connectivity
    if jira_url and jira_email and jira_token:
        try:
            headers = {
                "Authorization": "Basic "
                + base64.b64encode(f"{jira_email}:{jira_token}".encode()).decode(),
                "Accept": "application/json",
            }
            r = requests.get(
                jira_url.rstrip("/") + "/rest/api/3/serverInfo",
                headers=headers,
                timeout=6,
            )
            if r.ok:
                status("Jira API", True, "serverInfo reachable")
            else:
                status("Jira API", False, f"HTTP {r.status_code}: {r.text[:120]}")
        except Exception as e:
            status("Jira API", False, f"{type(e).__name__}: {e}")
    else:
        status("Jira API", False, "missing env; skipped request")

    # GitHub connectivity
    if gh_token and Github is not None:
        try:
            gh = Github(gh_token)
            user = gh.get_user()
            status("GitHub Auth", True, f"as {user.login}")
            if gh_owner and gh_name:
                full = f"{gh_owner}/{gh_name}"
                try:
                    repo = gh.get_repo(full)
                    status("GitHub Repo", True, repo.full_name)
                except Exception as e:
                    status("GitHub Repo", False, f"{type(e).__name__}: {e}")
            else:
                status("GitHub Repo", False, "owner/name missing; skipped get_repo")
        except Exception as e:
            status("GitHub Auth", False, f"{type(e).__name__}: {e}")
    elif Github is None:
        status("GitHub Auth", False, "PyGithub not installed: pip install PyGithub")
    else:
        status("GitHub Auth", False, "token missing; skipped auth")


if __name__ == "__main__":
    check_env()
