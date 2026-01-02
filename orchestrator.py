"""

Enhanced generator-based orchestrator with full workflow execution.

Contract: yields dict entries similar to the reference project:
 - status updates: {"step_name":..., "type":"status"|"success"|"error", "data":{...}}
 - HITL requests: {"type": "hitl_approve_task_list", "data": [...]}

Now performs actual:
- JIRA ticket creation
- Real file writing and git commits
- GitHub PR creation
- JIRA ticket updates with commit IDs
"""
import os
import uuid
from typing import List
from integrations.jira_client import JiraClient, create_workflow_ticket
from integrations.github_client import GitHubClient


class Orchestrator:
    def __init__(self, llm, rag):
        self.llm = llm
        self.rag = rag
        
        # Initialize integrations
        self.jira_client = JiraClient()
        self.github_client = GitHubClient()
        
        # Get target repo path from environment
        self.target_repo_path = os.getenv('TARGET_REPO_PATH')
        self.jira_project_key = os.getenv('JIRA_PROJECT_KEY', 'TEST')  # Default project that's more likely to exist
        
        print(f"[ORCHESTRATOR] Initialized with repo: {self.target_repo_path}")
        print(f"[ORCHESTRATOR] JIRA project: {self.jira_project_key}")
        print(f"[ORCHESTRATOR] JIRA enabled: {self.jira_client.is_enabled()}")
        print(f"[ORCHESTRATOR] GitHub enabled: {self.github_client.is_enabled()}")

    def handle_request(self, prompt: str, task_id: str, profile: dict):
        workflow_id = f"devaug-{uuid.uuid4().hex[:8]}"
        created_ticket_id = None
        commit_id = None
        pr_url = None
        
        try:
            # Step 1: Create JIRA ticket for tracking (if enabled)
            if self.jira_client.is_enabled():
                yield {"step_name": "Creating JIRA Ticket", "type": "status", 
                       "data": {"message": "Creating workflow tracking ticket", "workflow_id": workflow_id}}
                
                # First generate basic tasks to include in ticket
                quick_tasks = self.llm.generate_tasks(prompt)
                
                created_ticket_id = create_workflow_ticket(
                    project_key=self.jira_project_key,
                    intent=prompt,
                    tasks=quick_tasks,
                    workflow_id=workflow_id
                )
                
                if created_ticket_id:
                    yield {"step_name": "JIRA Ticket Created", "type": "success", 
                           "data": {"ticket_id": created_ticket_id, "message": f"Created ticket {created_ticket_id}"}}
                    # Update task_id to use the created ticket
                    task_id = created_ticket_id
                else:
                    yield {"step_name": "JIRA Creation Failed", "type": "error", 
                           "data": {"message": "Failed to create JIRA ticket, continuing without tracking"}}

            # Step 2: Decompose
            yield {"step_name": "Decompose Ticket", "type": "status", "data": {"message": "Decomposing user intent"}}
            tasks = self.llm.generate_tasks(prompt)
            yield {"type": "hitl_approve_task_list", "data": tasks}

            # receive approved tasks
            approved_tasks = (yield)  # expecting list[str]
            if not approved_tasks:
                yield {"step_name": "Abort", "type": "error", "data": {"message": "No tasks approved"}}
                return

            # Update JIRA with approved tasks
            if created_ticket_id and self.jira_client.is_enabled():
                tasks_text = "\n".join([f"{i+1}. {task}" for i, task in enumerate(approved_tasks)])
                self.jira_client.add_comment(created_ticket_id, 
                    f"## ✅ Tasks Approved by Human\n\n{tasks_text}\n\nProceeding with implementation...")

            yield {"step_name": "Per-Task RAG", "type": "status", "data": {"message": "Searching for context per task"}}
            master_plan = []

            for i, task in enumerate(approved_tasks):
                yield {"step_name": f"RAG for task {i+1}", "type": "status", "data": {"task": task}}
                candidates = self.rag.search(task)
                hitl_payload = {"task_index": i+1, "total_tasks": len(approved_tasks), "task_description": task, "context_candidates": candidates}
                chosen = (yield {"type": "hitl_review_context", "data": hitl_payload})
                # If the user explicitly skipped this task, continue
                if not chosen or chosen.get('action') == 'skip':
                    continue

                selected_context = chosen.get('context', [])

                # If no context candidates were provided or the user continued with an empty selection,
                # create a reasonable default plan step so the workflow can proceed to generate files.
                if not selected_context:
                    # Create a safe filename derived from the task description
                    def _safe_filename(text: str, maxlen: int = 40) -> str:
                        # keep alnum and underscore
                        cleaned = ''.join(c if (c.isalnum() or c in (' ', '_', '-')) else '_' for c in text)
                        cleaned = '_'.join(cleaned.strip().split())
                        return cleaned[:maxlen]

                    default_name = _safe_filename(task) or f'generated_{i+1}'
                    file_path = os.path.join('AppDemo', 'Services', f"{default_name}.cs")
                    plan_step = {"task_type": "generate", "instruction": f"Implement {task}", "target_file": file_path}
                    master_plan.append(plan_step)
                    print(f"[ORCHESTRATOR] No context for task {i+1}; created fallback plan step -> {file_path}")
                else:
                    # Create a plan step per selected context
                    for ctx in selected_context:
                        file_path = ctx.get('metadata', {}).get('filePath', f'generated_{i+1}.cs')
                        plan_step = {"task_type": "modify", "instruction": f"Implement {task}", "target_file": file_path}
                        master_plan.append(plan_step)

            if not master_plan:
                yield {"step_name": "No Plan", "type": "error", "data": {"message": "No actionable plan generated"}}
                return

            # Approve plan
            yield {"type": "hitl_approve_plan", "data": master_plan}
            approved_plan = (yield)
            if not approved_plan:
                yield {"step_name": "Abort", "type": "error", "data": {"message": "Plan not approved"}}
                return

            # Execute plan (generate code)
            file_change_staging = {}
            for step in approved_plan:
                tf = step.get('target_file') or f'generated_{workflow_id}.cs'
                instruction = step.get('instruction', '')
                yield {"step_name": f"Generate for {tf}", "type": "status", "data": {"instruction": instruction}}
                
                # Get relevant context for this file
                context_docs = []
                if os.path.exists(os.path.join(self.target_repo_path or ".", tf)):
                    try:
                        with open(os.path.join(self.target_repo_path or ".", tf), 'r') as f:
                            context_docs = [f.read()]
                    except:
                        pass
                
                generated = self.llm.generate_code(instruction, context_docs=context_docs)
                file_change_staging[tf] = {"status": "success", "content": generated, "error_log": None}

            # Preview & QA
            yield {"type": "hitl_preview_changes", "data": file_change_staging}
            user_review = (yield)
            if not user_review:
                yield {"step_name": "Abort", "type": "error", "data": {"message": "User did not approve changes"}}
                return

            # Step 3: Write files to disk and commit
            yield {"step_name": "Writing Files", "type": "status", "data": {"message": "Writing generated code to files"}}
            
            final_staged = {fp: d['content'] for fp, d in file_change_staging.items() if d.get('status') == 'success'}
            
            if self.target_repo_path and os.path.exists(self.target_repo_path):
                # Write files to actual repository
                written_files = []
                for file_path, content in final_staged.items():
                    full_path = os.path.join(self.target_repo_path, file_path)
                    try:
                        # Create directory if it doesn't exist
                        os.makedirs(os.path.dirname(full_path), exist_ok=True)
                        
                        with open(full_path, 'w', encoding='utf-8') as f:
                            f.write(content)
                        written_files.append(file_path)
                        # Emit both the relative file path and the absolute full path so UIs can locate it
                        yield {"step_name": f"File Written", "type": "status", 
                               "data": {"file": file_path, "full_path": full_path, "size": len(content)}}
                        print(f"[ORCHESTRATOR] Wrote file: {full_path} (size={len(content)})")
                    except Exception as e:
                        yield {"step_name": "File Write Error", "type": "error", 
                               "data": {"file": file_path, "error": str(e)}}

                # Step 4: Create Git commit
                if written_files and self.github_client.is_enabled():
                    yield {"step_name": "Creating Git Branch", "type": "status", "data": {"message": "Creating feature branch"}}
                    
                    branch_name = f"feature/{task_id.lower().replace(' ', '-')}-{workflow_id}"
                    commit_message = f"{task_id}: {prompt[:50]}...\n\nGenerated by DevAug 360\nWorkflow ID: {workflow_id}"
                    
                    if self.github_client.create_branch(branch_name, self.target_repo_path):
                        yield {"step_name": "Git Branch Created", "type": "success", 
                               "data": {"branch": branch_name}}
                        
                        # Commit changes
                        if self.github_client.commit_changes(self.target_repo_path, written_files, commit_message):
                            yield {"step_name": "Git Commit Created", "type": "success", 
                                   "data": {"message": "Files committed locally"}}
                            
                            # Get commit ID
                            try:
                                import git
                                repo = git.Repo(self.target_repo_path)
                                commit_id = repo.head.commit.hexsha[:12]  # Short SHA
                                
                                yield {"step_name": "Commit ID Generated", "type": "success", 
                                       "data": {"commit_id": commit_id}}
                                
                                # Push branch
                                if self.github_client.push_branch(self.target_repo_path, branch_name):
                                    yield {"step_name": "Git Push Complete", "type": "success", 
                                           "data": {"branch": branch_name, "commit_id": commit_id}}
                                    
                                    # Step 5: Update JIRA with commit ID
                                    if created_ticket_id and self.jira_client.is_enabled():
                                        repo_url = f"https://github.com/{self.github_client.repo_owner}/{self.github_client.repo_name}"
                                        if self.jira_client.update_with_commit(created_ticket_id, commit_id, repo_url):
                                            yield {"step_name": "JIRA Updated", "type": "success", 
                                                   "data": {"ticket_id": created_ticket_id, "commit_id": commit_id}}
                                    
                                    # Step 6: Create GitHub PR
                                    pr_title = f"{task_id}: {prompt[:80]}"
                                    pr_body = f"""## DevAug 360 Generated Implementation

**Original Intent:** {prompt}

**Approved Tasks:**
{chr(10).join([f"- {task}" for task in approved_tasks])}

**Files Changed:**
{chr(10).join([f"- {fp}" for fp in written_files])}

**Workflow ID:** {workflow_id}
**Commit ID:** {commit_id}
**JIRA Ticket:** {created_ticket_id if created_ticket_id else 'N/A'}

---
*This PR was generated automatically by DevAug 360 AI Development Platform*
*Please review carefully before merging*
"""
                                    
                                    pr_url = self.github_client.create_pull_request(
                                        branch_name=branch_name,
                                        title=pr_title, 
                                        body=pr_body,
                                        labels=[task_id] if task_id else []
                                    )
                                    
                                    if pr_url:
                                        yield {"step_name": "GitHub PR Created", "type": "success", 
                                               "data": {"pr_url": pr_url}}
                                        
                                        # Link PR to JIRA
                                        if created_ticket_id and self.jira_client.is_enabled():
                                            if self.jira_client.link_pr(created_ticket_id, pr_url):
                                                yield {"step_name": "JIRA PR Linked", "type": "success", 
                                                       "data": {"ticket_id": created_ticket_id, "pr_url": pr_url}}
                            except Exception as e:
                                yield {"step_name": "Git Error", "type": "error", 
                                       "data": {"message": f"Git operations failed: {str(e)}"}}
                else:
                    yield {"step_name": "GitHub Disabled", "type": "status", 
                           "data": {"message": "GitHub integration disabled - files written locally only"}}
            else:
                yield {"step_name": "No Target Repo", "type": "error", 
                       "data": {"message": f"Target repo path not configured or doesn't exist: {self.target_repo_path}"}}

            # Final success summary
            yield {"step_name": "Workflow Complete", "type": "success", 
                   "data": {
                       "workflow_id": workflow_id,
                       "ticket_id": created_ticket_id,
                       "commit_id": commit_id,
                       "pr_url": pr_url,
                       "files_changed": list(final_staged.keys())
                   }}

        except Exception as e:
            yield {"step_name": "Workflow Error", "type": "error", 
                   "data": {"message": f"Workflow failed: {str(e)}", "workflow_id": workflow_id}}
            import traceback
            print(f"[ORCHESTRATOR ERROR] {traceback.format_exc()}")

        return {
            "workflow_id": workflow_id,
            "ticket_details": {"id": created_ticket_id or task_id, "prompt": prompt}, 
            "staged_files": final_staged,
            "commit_id": commit_id,
            "pr_url": pr_url
        }
