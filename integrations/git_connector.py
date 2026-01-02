# In kickstart/git_connector.py
import os
import subprocess
import logging
from github import Github, GithubException
from typing import Dict

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

GITHUB_PAT = os.environ.get("GITHUB_PAT")

def _run_command(command, working_dir):
    logger.info(f"Running command: '{' '.join(command)}' in '{working_dir}'")
    result = subprocess.run(command, cwd=working_dir, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        if result.stdout: logger.error(f"STDOUT: {result.stdout.strip()}")
        if result.stderr: logger.error(f"STDERR: {result.stderr.strip()}")
    else:
        if result.stdout: logger.info(result.stdout.strip())
    return result.returncode == 0, result.stdout + result.stderr

def _configure_git_user(profile: dict):
    repo_path = profile["repository_path"]
    logger.info(f"--- Ensuring Git User is configured for repo: {repo_path} ---")
    _run_command(["git", "config", "user.name", "DevAug Agent"], repo_path)
    _run_command(["git", "config", "user.email", "devaug-agent@example.com"], repo_path)

def force_clean_repo(profile: dict):
    repo_path = profile["repository_path"]
    logger.info(f"--- Forcefully cleaning the repository at {repo_path} ---")
    _run_command(["git", "reset", "--hard", "HEAD"], repo_path)
    _run_command(["git", "clean", "-fd"], repo_path)

def create_and_checkout_branch(ticket_id: str, profile: dict):
    repo_path = profile["repository_path"]
    _configure_git_user(profile)
    force_clean_repo(profile)
    branch_name = f"feature/{ticket_id}"
    logger.info(f"--- Preparing repository {repo_path} for new branch {branch_name} ---")
    _run_command(["git", "checkout", "main"], repo_path)
    _run_command(["git", "pull"], repo_path)
    _run_command(["git", "branch", "-D", branch_name], repo_path) 
    success, output = _run_command(["git", "checkout", "-b", branch_name], repo_path)
    return success, branch_name

def commit_changes(ticket_id: str, summary: str, profile: dict):
    repo_path = profile["repository_path"]
    status_success, status_output = _run_command(["git", "status", "--porcelain"], repo_path)
    if not status_success: return False
    if not status_output.strip():
        logger.info("No changes to commit. Skipping commit step.")
        return True
    commit_message = f"{summary}" # The summary is already formatted by the workflow step
    add_success, _ = _run_command(["git", "add", "."], repo_path)
    if not add_success: return False
    commit_success, _ = _run_command(["git", "commit", "-m", commit_message], repo_path)
    return commit_success

def push_changes(branch_name: str, profile: dict):
    github_username = profile["github_username"]
    target_repo = profile["target_repo"]
    repo_path = profile["repository_path"]
    if not GITHUB_PAT or not github_username:
        raise ValueError("GITHUB_PAT or github_username is not configured.")
    authenticated_url = f"https://{github_username}:{GITHUB_PAT}@github.com/{target_repo}.git"
    command = ["git", "push", "-f", authenticated_url, branch_name]
    success, _ = _run_command(command, repo_path)
    return success

def create_pull_request(ticket_id: str, summary: str, description: str, branch_name: str, profile: dict) -> str:
    github_username = profile["github_username"]
    target_repo = profile["target_repo"]
    
    if not GITHUB_PAT:
        raise ValueError("GITHUB_PAT is not configured in the environment.")
    
    try:
        logger.info(f"Attempting to create PR with title '{summary}' for branch '{branch_name}'")
        g = Github(GITHUB_PAT)
        repo = g.get_repo(target_repo)
        
        pr_title = summary
        pr_body = f"Jira Ticket: [{ticket_id}](https://cgi-test-site.atlassian.net/browse/{ticket_id})\n\n**Description:**\n{description}\n\n*This PR was created automatically by the DevAug AI agent.*"
        
        existing_prs = repo.get_pulls(state='open', head=f'{github_username}:{branch_name}')
        if existing_prs.totalCount > 0:
            logger.warning(f"Pull request for branch '{branch_name}' already exists.")
            return existing_prs[0].html_url

        pr = repo.create_pull(title=pr_title, body=pr_body, head=branch_name, base="main")
        logger.info(f"Successfully created Pull Request: {pr.html_url}")
        return pr.html_url
    except GithubException as e:
        error_message = e.data.get("message", "Unknown GitHub API error")
        logger.error(f"GitHub API Error while creating PR: Status={e.status}, Message='{error_message}'")
        logger.error(f"Full GitHub API response: {e.data}")
        raise Exception(f"GitHub API Error: {error_message}") from e
    except Exception as e:
        logger.error(f"An unexpected error occurred while creating PR: {e}", exc_info=True)
        raise
