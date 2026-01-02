"""
Streamlit UI for DevAug 360 - Gate Keeper / Control Center

This is the main user interface implementing Human-in-the-Loop workflow.
Provides approval gates for all major decisions.
"""

import streamlit as st
import os
import sys
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from dotenv import load_dotenv
from orchestrator import Orchestrator
from rag_index import RAGIndex
from llm_wrapper import LLMClient
from integrations.jira_client import JiraClient
from integrations.github_client import GitHubClient

# Load environment
load_dotenv()

# Page configuration
st.set_page_config(
    page_title="DevAug 360 - AI-Assisted Development",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        font-weight: bold;
        color: #1E88E5;
        text-align: center;
        padding: 1rem;
    }
    .step-header {
        background: linear-gradient(90deg, #1E88E5 0%, #42A5F5 100%);
        color: white;
        padding: 0.5rem;
        border-radius: 5px;
        margin: 1rem 0;
    }
    .success-box {
        background-color: #4CAF50;
        color: white;
        padding: 1rem;
        border-radius: 5px;
        margin: 0.5rem 0;
    }
    .error-box {
        background-color: #F44336;
        color: white;
        padding: 1rem;
        border-radius: 5px;
        margin: 0.5rem 0;
    }
    .warning-box {
        background-color: #FF9800;
        color: white;
        padding: 1rem;
        border-radius: 5px;
        margin: 0.5rem 0;
    }
</style>
""", unsafe_allow_html=True)


def initialize_session_state():
    """Initialize session state variables."""
    if 'workflow_state' not in st.session_state:
        st.session_state.workflow_state = 'input'  # input, running, complete
    if 'current_step' not in st.session_state:
        st.session_state.current_step = ''
    if 'tasks' not in st.session_state:
        st.session_state.tasks = []
    if 'context_candidates' not in st.session_state:
        st.session_state.context_candidates = []
    if 'plan' not in st.session_state:
        st.session_state.plan = []
    if 'staged_changes' not in st.session_state:
        st.session_state.staged_changes = {}
    if 'qa_results' not in st.session_state:
        st.session_state.qa_results = {}
    if 'pr_url' not in st.session_state:
        st.session_state.pr_url = None
    if 'orchestrator_gen' not in st.session_state:
        st.session_state.orchestrator_gen = None
    if 'output_log' not in st.session_state:
        st.session_state.output_log = []
    if 'show_debug' not in st.session_state:
        st.session_state.show_debug = True
    # LLM override fields (initialized lazily from .env)
    if 'llm_model' not in st.session_state:
        try:
            from dotenv import dotenv_values
            vals = dotenv_values('.env')
            st.session_state.llm_model = vals.get('OLLAMA_MODEL', os.getenv('OLLAMA_MODEL', ''))
            st.session_state.llm_host = vals.get('OLLAMA_HOST_URL', os.getenv('OLLAMA_HOST_URL', ''))
        except Exception:
            st.session_state.llm_model = os.getenv('OLLAMA_MODEL', '')
            st.session_state.llm_host = os.getenv('OLLAMA_HOST_URL', '')


def render_header():
    """Render application header."""
    st.markdown('<div class="main-header">🤖 DevAug 360</div>', unsafe_allow_html=True)
    st.markdown('<p style="text-align: center; color: #666;">AI-Assisted Development Platform with Human-in-the-Loop</p>', unsafe_allow_html=True)
    st.divider()


def render_sidebar():
    """Render sidebar with configuration and status."""
    with st.sidebar:
        st.header("⚙️ Configuration")
        
        # Check integrations
        st.subheader("Integration Status")
        
        # Ollama status - force reload from .env and show UI overrides
        from dotenv import dotenv_values
        env_values = dotenv_values('.env')
        ollama_url_env = env_values.get('OLLAMA_HOST_URL', os.getenv('OLLAMA_HOST_URL', 'Not configured'))
        ollama_model_env = env_values.get('OLLAMA_MODEL', os.getenv('OLLAMA_MODEL', 'Not configured'))
        st.text(f"🧠 LLM (env): {ollama_model_env}")
        st.text(f"📡 Endpoint (env): {ollama_url_env}")

        st.divider()
        st.caption("LLM overrides (optional)")
        st.session_state.llm_model = st.text_input("Model", value=st.session_state.llm_model or str(ollama_model_env))
        st.session_state.llm_host = st.text_input("Host URL", value=st.session_state.llm_host or str(ollama_url_env))
        if st.button("Apply LLM Settings"):
            st.session_state.output_log.append(
                f"🔧 Applied LLM overrides: model={st.session_state.llm_model}, host={st.session_state.llm_host}")
            st.rerun()
        
        # JIRA status
        jira_client = JiraClient()
        jira_status = "✅ Connected" if jira_client.is_enabled() else "⚠️ Disabled"
        st.text(f"📋 JIRA: {jira_status}")
        if jira_client.is_enabled():
            st.session_state.jira_url = jira_client.server_url
        
        # GitHub status
        github_client = GitHubClient()
        github_status = "✅ Connected" if github_client.is_enabled() else "⚠️ Disabled"
        st.text(f"🐙 GitHub: {github_status}")
        if github_client.is_enabled():
            st.session_state.github_repo_url = f"https://github.com/{github_client.repo_owner}/{github_client.repo_name}"
        
        st.divider()
        
        # Workflow status
        st.subheader("Workflow Status")
        st.text(f"State: {st.session_state.workflow_state}")
        st.text(f"Current Step: {st.session_state.current_step}")
        
        st.divider()
        
        # Debug toggle
        st.session_state.show_debug = st.checkbox("Show Debug Output", value=st.session_state.show_debug)
        
        # Actions
        if st.button("🔄 Reset Workflow"):
            for key in list(st.session_state.keys()):
                del st.session_state[key]
            st.rerun()


def render_input_stage():
    """Render initial input stage for ticket/intent."""
    st.markdown('<div class="step-header">📝 Step 1: Enter Intent</div>', unsafe_allow_html=True)
    
    # Input method selection
    input_method = st.radio(
        "Input Method",
        ["Manual Input", "JIRA Ticket Import"],
        horizontal=True
    )
    
    intent = ""
    ticket_id = ""
    
    if input_method == "Manual Input":
        intent = st.text_area(
            "Describe what you want to build or modify:",
            placeholder="Example: Add tax calculation to the Order model",
            height=150
        )
        ticket_id = st.text_input(
            "Optional Ticket ID (for tracking):",
            placeholder="SCRUM-4"
        )
    else:
        # JIRA import
        ticket_id = st.text_input(
            "JIRA Ticket ID:",
            placeholder="SCRUM-4"
        )
        
        if ticket_id and st.button("Fetch from JIRA"):
            jira_client = JiraClient()
            if jira_client.is_enabled():
                ticket = jira_client.get_ticket(ticket_id)
                if ticket:
                    st.success(f"✅ Fetched: {ticket['summary']}")
                    intent = jira_client.extract_intent(ticket)
                    st.text_area("Intent extracted:", value=intent, height=150)
                else:
                    st.error("❌ Failed to fetch ticket")
            else:
                st.error("❌ JIRA integration not configured")
    
    st.divider()
    
    if st.button("▶️ Start Workflow", type="primary", disabled=not intent):
        # Initialize orchestrator
        try:
            st.session_state.output_log.append(f"🔧 Initializing LLM Client...")
            
            # Check environment before creating LLM client
            from dotenv import dotenv_values
            env_vals = dotenv_values('.env')
            st.session_state.output_log.append(f"📋 Loaded .env: OLLAMA_MODEL={env_vals.get('OLLAMA_MODEL', 'NOT FOUND')}")
            st.session_state.output_log.append(f"📋 Loaded .env: OLLAMA_HOST_URL={env_vals.get('OLLAMA_HOST_URL', 'NOT FOUND')}")
            
            # Prefer UI overrides if provided
            override_model = (st.session_state.llm_model or '').strip() or None
            override_host = (st.session_state.llm_host or '').strip() or None
            st.session_state.output_log.append(
                f"🧩 Using LLM settings => model={override_model or env_vals.get('OLLAMA_MODEL')}, host={override_host or env_vals.get('OLLAMA_HOST_URL')}"
            )

            # Export overrides to environment so legacy constructors also see them
            import os, inspect
            if override_model:
                os.environ['OLLAMA_MODEL'] = override_model
            if override_host:
                os.environ['OLLAMA_HOST_URL'] = override_host

            # Try new signature first; fallback to legacy constructor
            try:
                llm = LLMClient(host_url=override_host, model=override_model)
            except TypeError as te:
                try:
                    sig = str(inspect.signature(LLMClient.__init__))
                except Exception:
                    sig = "(unknown signature)"
                st.session_state.output_log.append(
                    f"⚠️ LLMClient doesn't accept overrides; falling back to env. __init__ signature: {sig}. Error: {te}"
                )
                llm = LLMClient()
            st.session_state.output_log.append(f"✅ LLM Client created: {llm.model} at {llm.api_url}")
            
            rag = RAGIndex()
            st.session_state.output_log.append(f"✅ RAG Index loaded")
            
            orchestrator = Orchestrator(llm=llm, rag=rag)
            st.session_state.output_log.append(f"✅ Orchestrator initialized")
            
            # Start workflow generator
            gen = orchestrator.handle_request(
                prompt=intent,
                task_id=ticket_id or "manual-1",
                profile={"repo_path": os.getenv('TARGET_REPO_PATH')}
            )
            
            st.session_state.orchestrator_gen = gen
            st.session_state.workflow_state = 'running'
            st.session_state.intent = intent
            st.session_state.ticket_id = ticket_id
            st.session_state.output_log.append(f"🚀 Workflow started!")
            
            st.rerun()
            
        except Exception as e:
            error_msg = f"❌ Failed to start workflow: {e}"
            st.error(error_msg)
            st.session_state.output_log.append(error_msg)
            import traceback
            st.session_state.output_log.append(traceback.format_exc())


def render_task_approval():
    """Render task list approval gate."""
    st.markdown('<div class="step-header">✅ Step 2: Approve Task List (HITL Gate #1)</div>', unsafe_allow_html=True)
    
    tasks = st.session_state.tasks
    st.session_state.output_log.append(f"🔍 DEBUG: Rendering task approval with {len(tasks)} tasks")
    
    # Store task values in session state to preserve across reruns
    if 'edited_tasks' not in st.session_state:
        st.session_state.edited_tasks = list(tasks)  # Copy the original tasks
        st.session_state.output_log.append(f"🔍 DEBUG: Initialized edited_tasks with {len(tasks)} items")
    
    # Allow editing
    for i, task in enumerate(tasks):
        col1, col2 = st.columns([0.9, 0.1])
        with col1:
            # Log current task value before input
            st.session_state.output_log.append(f"🔍 DEBUG: Task {i} current value: {st.session_state.edited_tasks[i] if i < len(st.session_state.edited_tasks) else task}")
            
            task_value = st.text_input(
                f"Task {i+1}",
                value=st.session_state.edited_tasks[i] if i < len(st.session_state.edited_tasks) else task,
                key=f"task_{i}"
            )
            
            # Log after input
            st.session_state.output_log.append(f"🔍 DEBUG: Task {i} new value: {task_value}")
            
            if i < len(st.session_state.edited_tasks):
                st.session_state.edited_tasks[i] = task_value
                st.session_state.output_log.append(f"🔍 DEBUG: Updated edited_tasks[{i}]")
    
    col1, col2 = st.columns(2)
    with col1:
        if st.button("✅ Approve Tasks", type="primary"):
            st.session_state.output_log.append("🔍 DEBUG: Approve button clicked")
            
            # Filter out empty tasks
            approved_tasks = [t.strip() for t in st.session_state.edited_tasks if t and t.strip()]
            st.session_state.output_log.append(f"🔍 DEBUG: Filtered {len(approved_tasks)} non-empty tasks")
            
            if approved_tasks:
                st.session_state.output_log.append(f"🔍 DEBUG: Storing approval with tasks: {approved_tasks}")
                # Store approval in session state
                st.session_state.task_approval = {
                    "approved": True,
                    "tasks": approved_tasks
                }
                st.session_state.output_log.append("🔍 DEBUG: Stored task_approval in session state")
                
                # Clear edited tasks for next run
                del st.session_state.edited_tasks
                st.session_state.output_log.append("🔍 DEBUG: Cleared edited_tasks")
                
                if 'new_task_added' in st.session_state:
                    del st.session_state.new_task_added
                st.rerun()
            else:
                st.error("❌ Abort: No tasks approved")
                st.session_state.output_log.append("❌ DEBUG: Approval aborted - no tasks")
                return None

    # Return stored approval if exists
    if hasattr(st.session_state, 'task_approval'):
        approval = st.session_state.task_approval
        st.session_state.output_log.append(f"🔍 DEBUG: Returning stored approval: {approval}")
        del st.session_state.task_approval
        return approval
    
    st.session_state.output_log.append("🔍 DEBUG: No approval to return yet")
    return None


def render_context_selector():
    """Render context file selection gate."""
    st.markdown('<div class="step-header">📂 Step 3: Select Context Files (HITL Gate #2)</div>', unsafe_allow_html=True)
    
    candidates = st.session_state.context_candidates
    current_task = st.session_state.get('current_task_desc', 'Task')
    
    st.write(f"**Task:** {current_task}")
    st.write("Select relevant files for context:")
    
    selected = []
    for i, candidate in enumerate(candidates[:10]):  # Limit to top 10
        file_path = candidate.get('metadata', {}).get('filePath', 'Unknown')
        score = candidate.get('score', 0)
        
        if st.checkbox(
            f"📄 {file_path} (relevance: {score:.2f})",
            value=(i < 3),  # Auto-select top 3
            key=f"ctx_{i}"
        ):
            selected.append(candidate)
    
    col1, col2 = st.columns(2)
    with col1:
        if st.button("✅ Continue with Selected", type="primary"):
            return {"action": "continue", "context": selected}
    with col2:
        if st.button("⏭️ Skip This Task"):
            return {"action": "skip"}
    
    return None


def render_plan_approval():
    """Render execution plan approval gate."""
    st.markdown('<div class="step-header">📋 Step 4: Approve Execution Plan (HITL Gate #3)</div>', unsafe_allow_html=True)
    
    plan = st.session_state.plan
    
    st.write("Review and approve the execution plan:")
    
    approved_plan = []
    for i, step in enumerate(plan):
        with st.expander(f"Step {i+1}: {step.get('task_type', 'modify').upper()} - {step.get('target_file', 'Unknown')}"):
            task_type = st.selectbox(
                "Task Type",
                ["modify", "generate", "delete"],
                index=["modify", "generate", "delete"].index(step.get('task_type', 'modify')),
                key=f"plan_type_{i}"
            )
            target_file = st.text_input(
                "Target File",
                value=step.get('target_file', ''),
                key=f"plan_file_{i}"
            )
            instruction = st.text_area(
                "Instruction",
                value=step.get('instruction', ''),
                key=f"plan_inst_{i}"
            )
            
            approved_plan.append({
                "task_type": task_type,
                "target_file": target_file,
                "instruction": instruction
            })
    
    col1, col2 = st.columns(2)
    with col1:
        if st.button("✅ Approve Plan", type="primary"):
            return approved_plan
    with col2:
        if st.button("❌ Reject"):
            st.session_state.workflow_state = 'input'
            st.rerun()
    
    return None


def render_code_review():
    """Render code preview and approval gate."""
    st.markdown('<div class="step-header">👀 Step 5: Review Generated Code (HITL Gate #4)</div>', unsafe_allow_html=True)
    
    staged = st.session_state.staged_changes
    
    st.write(f"Review changes to {len(staged)} file(s):")
    
    for file_path, data in staged.items():
        with st.expander(f"📄 {file_path}"):
            content = data.get('content', '')
            
            # Show code with syntax highlighting
            st.code(content, language='csharp')
            
            # Option to edit
            if st.checkbox(f"Edit {file_path}", key=f"edit_{file_path}"):
                edited = st.text_area(
                    "Modified code:",
                    value=content,
                    height=300,
                    key=f"edited_{file_path}"
                )
                data['content'] = edited
    
    col1, col2 = st.columns(2)
    with col1:
        if st.button("✅ Approve Changes", type="primary"):
            return {"approved": True, "changes": staged}
    with col2:
        if st.button("🔄 Regenerate"):
            # TODO: Implement regeneration
            st.warning("Regeneration not yet implemented")
    
    return None


def render_qa_results():
    """Render QA results and approval gate."""
    st.markdown('<div class="step-header">🧪 Step 6: QA Results (HITL Gate #5)</div>', unsafe_allow_html=True)
    
    qa = st.session_state.qa_results
    
    success = qa.get('success', False)
    
    if success:
        st.markdown('<div class="success-box">✅ All QA checks passed!</div>', unsafe_allow_html=True)
    else:
        st.markdown('<div class="error-box">❌ QA checks failed</div>', unsafe_allow_html=True)
    
    # Show details
    col1, col2, col3 = st.columns(3)
    with col1:
        coverage = qa.get('coverage', 0)
        st.metric("Test Coverage", f"{coverage}%")
    with col2:
        static_issues = qa.get('static_analysis', {}).get('total_issues', 0)
        st.metric("Static Analysis Issues", static_issues)
    with col3:
        security_issues = qa.get('security', {}).get('total_issues', 0)
        st.metric("Security Issues", security_issues)
    
    # Test log
    with st.expander("📋 View Test Log"):
        st.code(qa.get('test_log', 'No log available'))
    
    col1, col2 = st.columns(2)
    with col1:
        if st.button("✅ Proceed to GitOps", type="primary", disabled=not success):
            return {"approved": True}
    with col2:
        if st.button("❌ Fix Issues"):
            # Go back to code review
            st.session_state.current_step = 'code_review'
            st.rerun()
    
    return None


def render_complete():
    """Render workflow completion with real results."""
    st.markdown('<div class="success-box">🎉 Workflow Complete!</div>', unsafe_allow_html=True)
    
    # Get final workflow results from session state
    workflow_data = st.session_state.get('final_workflow_data', {})
    
    ticket_id = workflow_data.get('ticket_id')
    commit_id = workflow_data.get('commit_id') 
    pr_url = workflow_data.get('pr_url')
    workflow_id = workflow_data.get('workflow_id')
    
    # Display key results with links
    col1, col2, col3 = st.columns(3)
    
    with col1:
        if ticket_id:
            st.markdown(f"### 🎫 JIRA Ticket")
            st.markdown(f"**{ticket_id}**")
            if st.session_state.get('jira_url'):
                jira_url = f"{st.session_state.jira_url}/browse/{ticket_id}"
                st.markdown(f"[View Ticket →]({jira_url})")
        else:
            st.markdown("### 🎫 JIRA Ticket")
            st.markdown("*Not created*")
    
    with col2:
        if commit_id:
            st.markdown(f"### 🔄 Git Commit")
            st.markdown(f"`{commit_id}`")
            if st.session_state.get('github_repo_url'):
                commit_url = f"{st.session_state.github_repo_url}/commit/{commit_id}"
                st.markdown(f"[View Commit →]({commit_url})")
        else:
            st.markdown("### 🔄 Git Commit")
            st.markdown("*Not created*")
    
    with col3:
        if pr_url:
            st.markdown(f"### 🚀 Pull Request")
            st.markdown(f"[View PR →]({pr_url})")
        else:
            st.markdown("### 🚀 Pull Request") 
            st.markdown("*Not created*")

    st.divider()
    
    # Workflow Summary
    st.subheader("📊 Workflow Summary")
    
    summary_data = {
        "Workflow ID": workflow_id or "N/A",
        "Intent": st.session_state.get('intent', 'N/A')[:100] + "...",
        "Tasks Approved": len(st.session_state.get('approved_tasks', [])),
        "Files Changed": len(st.session_state.staged_changes),
        "JIRA Integration": "✅ Enabled" if ticket_id else "⚠️ Disabled",
        "GitHub Integration": "✅ Enabled" if commit_id else "⚠️ Disabled"
    }
    
    for key, value in summary_data.items():
        st.write(f"**{key}:** {value}")
    
    # Changed Files Detail
    if st.session_state.staged_changes:
        with st.expander(f"📁 View Changed Files ({len(st.session_state.staged_changes)})"):
            for file_path, content in st.session_state.staged_changes.items():
                st.markdown(f"**📄 {file_path}**")
                if isinstance(content, dict):
                    content = content.get('content', str(content))
                st.code(content[:500] + ("..." if len(str(content)) > 500 else ""), language='csharp')
                st.divider()

    # Integration Status
    st.subheader("🔗 Integration Status")
    
    integrations = []
    if ticket_id:
        integrations.append(f"✅ JIRA ticket {ticket_id} created and updated")
    if commit_id:
        integrations.append(f"✅ Git commit {commit_id} created and pushed")
    if pr_url:
        integrations.append(f"✅ GitHub PR created and linked")
    
    if not integrations:
        integrations = ["⚠️ No integrations were executed (check configuration)"]
    
    for integration in integrations:
        st.write(integration)
    
    st.divider()
    
    # Action buttons
    col1, col2, col3 = st.columns(3)
    
    with col1:
        if st.button("🔄 Start New Workflow"):
            for key in list(st.session_state.keys()):
                del st.session_state[key]
            st.rerun()
    
    with col2:
        if pr_url and st.button("📋 Copy PR Link"):
            st.write(f"PR URL: {pr_url}")
    
    with col3:
        if ticket_id and st.button("🎫 Copy Ticket ID"):
            st.write(f"Ticket: {ticket_id}")


def drive_workflow():
    """Drive the orchestrator generator through its workflow steps."""
    gen = st.session_state.orchestrator_gen
    
    if gen is None:
        st.error("❌ No active workflow generator")
        return
    
    try:
        # Get next message from orchestrator
        if 'pending_message' not in st.session_state:
            # Prevent re-entrancy into the same generator which can happen on Streamlit reruns
            if st.session_state.get('gen_busy', False):
                st.info("⏳ Waiting for orchestrator...")
                st.stop()
            st.session_state['gen_busy'] = True
            try:
                # First call or after sending a response
                msg = next(gen)
            except StopIteration:
                st.session_state['gen_busy'] = False
                # Generator exhausted - workflow complete
                st.session_state.workflow_state = 'complete'
                st.rerun()
                return
            except ValueError as ve:
                # e.g., "generator already executing" – allow another rerun to settle
                st.session_state['gen_busy'] = False
                st.session_state.output_log.append(f"⚠️ Generator busy: {ve}")
                st.rerun()
                return
            st.session_state['gen_busy'] = False
            st.session_state.pending_message = msg
        else:
            msg = st.session_state.pending_message
        
        # Handle None message (generator may be exhausted or returned None)
        if msg is None:
            st.session_state.workflow_state = 'complete'
            st.rerun()
            return
        
        msg_type = msg.get('type', 'status')
        
        # Handle status messages
        if msg_type == 'status':
            step_name = msg.get('step_name', 'Processing')
            data = msg.get('data', {})
            st.session_state.current_step = step_name
            
            log_msg = f"⏳ {step_name}: {data.get('message', str(data))}"
            st.session_state.output_log.append(log_msg)
            
            st.info(f"⏳ {step_name}")
            st.json(data)
            
            # Auto-advance on status messages
            if 'pending_message' in st.session_state:
                del st.session_state.pending_message
            st.rerun()
            
        elif msg_type == 'success':
            step_name = msg.get('step_name', 'Success')
            data = msg.get('data', {})
            st.session_state.current_step = step_name
            
            log_msg = f"✅ {step_name}: {data.get('message', str(data))}"
            st.session_state.output_log.append(log_msg)
            
            # Store important workflow data
            if step_name == "Workflow Complete":
                st.session_state.final_workflow_data = data
                st.session_state.workflow_state = 'complete'
                if 'pending_message' in st.session_state:
                    del st.session_state.pending_message
                st.rerun()
                return
            elif "Ticket Created" in step_name:
                st.session_state.created_ticket_id = data.get('ticket_id')
            elif "Commit ID Generated" in step_name:
                st.session_state.commit_id = data.get('commit_id')
            elif "PR Created" in step_name:
                st.session_state.pr_url = data.get('pr_url')
            
            st.success(f"✅ {step_name}")
            st.json(data)
            
            # Auto-advance on success messages
            if 'pending_message' in st.session_state:
                del st.session_state.pending_message
            st.rerun()
            
        elif msg_type == 'error':
            step_name = msg.get('step_name', 'Error')
            data = msg.get('data', {})
            st.error(f"❌ {step_name}: {data.get('message', 'Unknown error')}")
            
            if st.button("🔄 Reset Workflow"):
                st.session_state.workflow_state = 'input'
                st.rerun()
        
        # Handle HITL gates
        elif msg_type == 'hitl_approve_task_list':
            st.session_state.output_log.append(f"🔄 DEBUG: Received hitl_approve_task_list message")
            st.session_state.tasks = msg.get('data', [])
            st.session_state.output_log.append(f"🔄 DEBUG: Stored {len(st.session_state.tasks)} tasks in session")
            
            # Check if we have a pending send from previous rerun
            if 'pending_send' in st.session_state:
                tasks = st.session_state.pending_send
                st.session_state.output_log.append(f"🔄 DEBUG: Retrieved pending_send with {len(tasks)} tasks")
                del st.session_state.pending_send
                st.session_state.output_log.append("🔄 DEBUG: Cleared pending_send")
                
                try:
                    st.session_state.output_log.append("🔄 DEBUG: Attempting to send to generator")
                    st.session_state.output_log.append(f"🔄 DEBUG: Sending tasks: {tasks}")
                    
                    # Send the list to the generator
                    next_msg = gen.send(tasks)
                    
                    st.session_state.output_log.append("✅ DEBUG: Successfully sent to generator")
                    st.session_state.output_log.append(f"✅ DEBUG: Received next message: {next_msg}")
                    
                    # Store the next message from generator
                    st.session_state.pending_message = next_msg
                    st.session_state.output_log.append("🔄 DEBUG: Stored next message as pending_message")
                    st.rerun()
                except StopIteration:
                    st.session_state.output_log.append("✅ DEBUG: Generator completed")
                    st.session_state.workflow_state = 'complete'
                    st.rerun()
                except Exception as e:
                    st.session_state.output_log.append(f"❌ DEBUG: Generator.send() failed: {str(e)}")
                    import traceback
                    st.session_state.output_log.append(traceback.format_exc())
                    raise
            else:
                # First time seeing this message - render UI and wait for approval
                result = render_task_approval()
                st.session_state.output_log.append(f"🔄 DEBUG: render_task_approval() returned: {result}")
                
                if result and result.get('approved'):
                    st.session_state.output_log.append(f"🔄 DEBUG: Got approval with {len(result['tasks'])} tasks")
                    st.session_state.pending_send = result['tasks']  # Store just the list
                    st.session_state.approved_tasks = result['tasks']  # Store for summary
                    st.session_state.output_log.append("🔄 DEBUG: Stored pending_send")
                    st.rerun()
                else:
                    st.session_state.output_log.append("🔄 DEBUG: No pending_send - waiting for user input")
                    st.stop()
                
        elif msg_type == 'hitl_review_context':
            data = msg.get('data', {})
            st.session_state.context_candidates = data.get('context_candidates', [])
            st.session_state.current_task_desc = data.get('task_description', '')
            st.session_state.current_step = f"Select Context (Task {data.get('task_index', 1)}/{data.get('total_tasks', 1)})"
            
            result = render_context_selector()
            if result:
                # Send selection back to generator
                gen.send(result)
                if 'pending_message' in st.session_state:
                    del st.session_state.pending_message
                st.rerun()
        
        elif msg_type == 'hitl_approve_plan':
            st.session_state.plan = msg.get('data', [])
            st.session_state.current_step = 'Approve Plan'
            
            result = render_plan_approval()
            if result:
                # Send approved plan back
                gen.send(result)
                if 'pending_message' in st.session_state:
                    del st.session_state.pending_message
                st.rerun()
        
        elif msg_type == 'hitl_preview_changes':
            st.session_state.staged_changes = msg.get('data', {})
            st.session_state.current_step = 'Review Code'
            
            result = render_code_review()
            if result and result.get('approved'):
                # Send approval back
                gen.send(result)
                if 'pending_message' in st.session_state:
                    del st.session_state.pending_message
                st.rerun()
        
        else:
            st.warning(f"⚠️ Unknown message type: {msg_type}")
            st.json(msg)
        
        # Stop button
        if st.button("⏹️ Stop Workflow"):
            st.session_state.workflow_state = 'input'
            if 'pending_message' in st.session_state:
                del st.session_state.pending_message
            st.rerun()
            
    except StopIteration:
        # Generator finished
        st.session_state.workflow_state = 'complete'
        st.rerun()
    except Exception as e:
        st.error(f"❌ Workflow error: {e}")
        import traceback
        st.code(traceback.format_exc())
        
        if st.button("🔄 Reset Workflow"):
            st.session_state.workflow_state = 'input'
            st.rerun()



def render_debug_output():
    """Render debug/output window."""
    if st.session_state.show_debug and st.session_state.output_log:
        with st.expander("📊 Debug Output & Logs", expanded=True):
            st.text_area(
                "System Output",
                value="\n".join(st.session_state.output_log),
                height=300,
                key="debug_output"
            )
            if st.button("Clear Logs"):
                st.session_state.output_log = []
                st.rerun()


def main():
    """Main application loop."""
    initialize_session_state()
    render_header()
    render_sidebar()
    
    # Always show debug output at the top if enabled
    render_debug_output()
    
    # Route based on workflow state
    if st.session_state.workflow_state == 'input':
        render_input_stage()
    elif st.session_state.workflow_state == 'complete':
        render_complete()
    else:
        # Running workflow - drive the orchestrator generator
        drive_workflow()


if __name__ == "__main__":
    main()