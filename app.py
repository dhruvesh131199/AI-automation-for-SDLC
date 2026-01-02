import streamlit as st
import sys
import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Get project path from environment and add to sys.path
project_path = os.getenv('PROJECT_PATH')
if not project_path:
    project_path = str(Path(__file__).parent)
    
sys.path.insert(0, project_path)

# Also add indexing folder for nodesandRelations imports
indexing_path = os.path.join(project_path, 'indexing', 'updatedIndexing')
sys.path.insert(0, indexing_path)


# Import your helpers
from components.neo4jmanager import Neo4jConnectionManager
from components.chroma_client_helper import ChromaClientSingleton
from indexing.updatedIndexing.updateNeo4j import neo4j_indexing
from indexing.chromaDBIndexing.chromaIndexer import chromadb_indexing
from codeUpdate.intent_node_fetcher import IntentNodeFetcher
from codeUpdate.adjacentNodes import Neo4jAdjacentFetcher
from codeUpdate.codeUpdate import CodeUpdateEngine
from integrations.jira_client import JiraClient
from integrations.github_client import GitHubClient

# Optional: Import your indexers (logic added later)
# from indexing.chromaIndexer import ChromaIndexer
# from indexing.neo4jIndexer import Neo4jIndexer


st.set_page_config(page_title="DevAug360 Control Panel", layout="wide")

# ============================================================
# Sidebar (Left 1/4th panel)
# ============================================================

# -------------------------------
# Initialize Session State
# -------------------------------
def init_state():
    defaults = {
        "neo4j_connected": False,
        "neo4j_driver": None,
        "chroma_connected": False,
        "chroma_client": None,
        "jira_connected": False,
        "github_connected": False,
        "run_neo4j_index": False,
        "run_chroma_index": False,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v

init_state()

# -------------------------------
# Sidebar: Connections & Indexing
# -------------------------------
st.sidebar.title("🔧 System Controls")
st.sidebar.subheader("Connections")

# --- Neo4j ---
neo4j_status = st.sidebar.empty()
if st.sidebar.button("Connect Neo4j", disabled=st.session_state.neo4j_connected):
    try:
        neo4j = Neo4jConnectionManager.get_instance()
        st.session_state.neo4j_connected = True
        st.session_state.neo4j_driver = neo4j
    except Exception as e:
        st.sidebar.error(f"Neo4j connection failed: {e}")

if st.session_state.neo4j_connected:
    neo4j_status.success("🟢 Neo4j Connected")
else:
    neo4j_status.warning("🔴 Neo4j Not Connected")

# --- ChromaDB ---
chroma_status = st.sidebar.empty()
if st.sidebar.button("Connect ChromaDB", disabled=st.session_state.chroma_connected):
    try:
        client = ChromaClientSingleton.get_instance(
            path=os.getenv("CHROMADB_PATH", "./chroma_db"),
            collection_name=os.getenv("CHROMADB_COLLECTION", "codebase"),
            allow_reset=True
        )
        st.session_state.chroma_connected = True
        st.session_state.chroma_client = client
    except Exception as e:
        st.sidebar.error(f"ChromaDB connection failed: {e}")

if st.session_state.chroma_connected:
    chroma_status.success("🟢 ChromaDB Connected")
else:
    chroma_status.warning("🔴 ChromaDB Not Connected")


# -------------------------------
# Indexing Controls
# -------------------------------
st.sidebar.subheader("Indexing")

if st.sidebar.button("Run Neo4j Indexing"):
    st.session_state.run_neo4j_index = True

if st.sidebar.button("Run ChromaDB Indexing"):
    st.session_state.run_chroma_index = True

# -------------------------------
# Run Indexing (output only in CMD)
# -------------------------------
if st.session_state.get("run_neo4j_index", False):
    st.info("🔄 Running Neo4j indexing... (see terminal for logs)")
    try:
        neo4j_indexing()
        st.success("✅ Neo4j indexing completed!")
    except Exception as e:
        st.error(f"❌ Neo4j indexing failed: {e}")
    st.session_state.run_neo4j_index = False

if st.session_state.get("run_chroma_index", False):
    st.info("🔄 Running ChromaDB indexing... (see terminal for logs)")
    try:
        chromadb_indexing()
        st.success("✅ ChromaDB indexing completed!")
    except Exception as e:
        st.error(f"❌ ChromaDB indexing failed: {e}")
    st.session_state.run_chroma_index = False



# ===========================================================
# RIGHT SIDE — HUMAN-IN-THE-LOOP WORKFLOW
# ===========================================================

st.header("AI Developer Assistant Control Panel")

# -----------------------------------------------------------
# STEP 1: Select ticket input method
# -----------------------------------------------------------
st.subheader("Step 1: Provide Ticket Input")

ticket_source = st.radio(
    "Ticket Source",
    ["Fetch from Jira", "Manual Input"],
    key="ticket_source"
)

if ticket_source == "Fetch from Jira":
    st.subheader("Jira Ticket Fetch")

    ticket_number = st.text_input(
        "Enter Jira Ticket Key (e.g., DEV-123)",
        key="jira_ticket_key"
    )

    fetch_clicked = st.button("Fetch Ticket", key="fetch_jira")

    if fetch_clicked:
        try:
            jira = JiraClient()
            description = jira.fetch_ticket_description(ticket_number)

            st.session_state.ticket_text = description
            st.success("Ticket fetched successfully!")
        except Exception as e:
            st.error(f"Failed to fetch Jira ticket: {e}")

# 👇 THIS is the missing part
if "ticket_text" in st.session_state and st.session_state.ticket_text:
    st.subheader("Jira Ticket Description")
    st.text_area(
        "Fetched Description",
        st.session_state.ticket_text,
    )

# Manual option
else:
    st.session_state.ticket_text = st.text_area(
        "Enter Ticket Description",
        height=150
    )

# Only continue if ticket text exists
if st.session_state.get("ticket_text"):
    st.success("Ticket description loaded!")

# -----------------------------------------------------------
# STEP 2: Extract Intent
# -----------------------------------------------------------
st.subheader("Step 2: Extract Developer Intent")

if st.button("Extract Intent"):
    try:
        fetcher = IntentNodeFetcher()
        intent = fetcher.extract_intent(st.session_state.ticket_text)
        st.session_state.intent_text = intent
        st.success("Intent extracted successfully!")
    except Exception as e:
        st.error(f"Failed to extract intent: {e}")

# Display extracted intent
if st.session_state.get("intent_text"):
    st.info(f"**Extracted Intent:**\n\n{st.session_state.intent_text}")

# -----------------------------------------------------------
# STEP 3: Generate Search Queries
# -----------------------------------------------------------
st.subheader("Step 3: Generate Search Queries")

if st.button("Generate Queries"):
    if not st.session_state.get("intent_text"):
        st.error("Please extract intent first.")
    else:
        try:
            fetcher = IntentNodeFetcher()
            queries = fetcher.generate_search_queries(st.session_state.intent_text)
            st.session_state.queries = queries
            st.success("Queries generated successfully!")
        except Exception as e:
            st.error(f"Failed to generate queries: {e}")

# Show queries
if st.session_state.get("queries"):
    st.write("### 🔍 Search Queries")
    for q in st.session_state.queries:
        st.code(q)

# -----------------------------------------------------------
# STEP 4: Query ChromaDB for Top Node
# -----------------------------------------------------------
st.subheader("Step 4: Retrieve Top Code Node")

if st.button("Fetch Top Node"):
    if not st.session_state.get("queries"):
        st.error("Please generate queries first.")
    else:
        try:
            fetcher = IntentNodeFetcher()
            results = fetcher.query_chroma(st.session_state.queries, n_results=1)
            top_node = fetcher.get_top_node(results)
            st.session_state.top_node = top_node
            st.success("Top node retrieved!")
        except Exception as e:
            st.error(f"Failed to query ChromaDB: {e}")


# ---------------------------------------------------------------------
# Utilities: cached engine & fetcher
# ---------------------------------------------------------------------
@st.cache_resource
def get_code_update_engine():
    # returns a cached instance of CodeUpdateEngine
    return CodeUpdateEngine()

# @st.cache_resource
# def get_adjacent_fetcher():
#     # returns a cached instance of Neo4jAdjacentFetcher
#     return Neo4jAdjacentFetcher()

# ---------------------------------------------------------------------
# STEP 5–6: Root File Impact Analysis + Human-in-the-loop Update
# ---------------------------------------------------------------------

if st.session_state.get("top_node"):
    st.write("### Top Matching Code Node")

    top_node = st.session_state.top_node
    #root_file = top_node.get("file")
    root_document = top_node.get("document")
    root_node_data = top_node.get("node_data", {})

    st.write(f"**Node ID:** {top_node['id']}")
    st.write(f"**Node File Path:** {root_node_data.get("file")}")
    st.code(root_document, language="csharp")

    st.markdown("---")
    st.subheader("Step 5: Prepare Root File Update")

    # -----------------------------
    # Session state initialization
    # -----------------------------
    if "root_update" not in st.session_state:
        st.session_state.root_update = None

    if "root_applied" not in st.session_state:
        st.session_state.root_applied = False

    engine = get_code_update_engine()

    # -----------------------------
    # Generate update
    # -----------------------------
    if not st.session_state.root_update:
        if st.button("Generate Root File Update"):
            try:
                result = engine.process_root_file(
                    root_node_data.get("file"),
                    st.session_state.get("intent_text", "")
                )
                st.session_state.root_update = result
                st.success("Root file update generated.")
            except Exception as e:
                st.error(f"Failed to generate root update: {e}")

    # -----------------------------
    # Review & Apply
    # -----------------------------
    else:
        ru = st.session_state.root_update

        st.subheader("Step 6: Review Root File Update")

        st.write(f"**Preview for:** {ru['file_path']}")
        st.subheader("Diff")
        st.code(ru["diff"], language="diff")

        with st.expander("Show full updated file"):
            st.code(ru["updated"], language="csharp")

        col1, col2 = st.columns(2)

        with col1:
            if st.button("✅ Approve & Apply Update"):
                try:
                    engine.apply_update(ru["file_path"], ru["updated"])
                    st.session_state.root_applied = True
                    st.success("Root file updated successfully.")
                except Exception as e:
                    st.error(f"Failed to apply update: {e}")

        with col2:
            if st.button("❌ Skip Update"):
                st.session_state.root_update = None
                st.session_state.root_applied = False
                st.info("Update skipped.")

        if st.session_state.root_applied:
            st.success("🎉 Root file update completed.")

        if st.session_state.root_applied:
            st.markdown("---")
            st.subheader("Step 7: Push Changes to GitHub (Optional)")

            push_choice = st.radio(
                "Do you want to push this change to GitHub?",
                ["No", "Yes"],
                key="push_to_github"
            )

            if push_choice == "Yes":
                branch_name = st.text_input(
                    "Enter branch name (without prefix):",
                    placeholder="jira-123-null-fix"
                )

                if branch_name:
                    full_branch = f"ai/{branch_name}"
                    REPO_PATH = os.getenv("TARGET_REPO_PATH", "./testCSharpProject")

                    if st.button("Commit & Push to GitHub"):
                        try:
                            github = GitHubClient(repo_path=REPO_PATH)

                            github.create_branch(full_branch)
                            github.commit_all(f"AI update: {branch_name}")
                            github.push(full_branch)

                            st.success(f"✅ Changes pushed to `{full_branch}`")

                        except Exception as e:
                            st.error(f"❌ GitHub push failed: {e}")


else:
    st.info("No top node selected yet. Complete earlier steps to continue.")
