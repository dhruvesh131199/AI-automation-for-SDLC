# DevAug 360 - Technical Approach & Architecture

**Presented to:** Development Team  
**Date:** October 17, 2025  
**Status:** Working Prototype Complete

---

## 1. Design Philosophy: Augmentation, Not Replacement

We deliberately avoided the "black box AI" trap. Instead of building a system that _replaces_ developers, we designed **a pair programmer with explicit approval gates**. Every critical decision—task decomposition, context selection, code generation, QA results—requires human review before proceeding. This isn't just safety theater; it's how we maintain trust and ensure the AI learns from developer corrections.

---

## 2. Core Architecture Decisions

### 2.1 Generator-Based Orchestration (Not State Machines)

Most AI workflows use rigid state machines or complex graph orchestrators (LangGraph, etc.). We chose **Python generators with bidirectional communication**:

```python
def handle_request(self, prompt: str, task_id: str, profile: dict):
    # Yield status updates
    yield {"step_name": "Decompose", "type": "status", ...}
    
    # Yield HITL request and WAIT for human input
    tasks = self.llm.generate_tasks(prompt)
    approved_tasks = (yield {"type": "hitl_approve_task_list", "data": tasks})
    
    # Continue with approved input
    for task in approved_tasks:
        # ... next steps
```

**Why?**
- **Pause/Resume**: Natural control flow that suspends at HITL gates
- **Simplicity**: No complex state management or graph traversal
- **Debuggability**: Standard Python stack traces, easy to step through
- **Extensibility**: Add new gates by inserting `yield` statements

This is the heart of the system. The orchestrator doesn't "run" the workflow—it **yields control** to the UI at every decision point.

---

### 2.2 Hybrid RAG: Scout & Reinforce Strategy

We implemented a **two-tier retrieval system** instead of relying solely on semantic search:

#### Tier 1: Semantic Search (ChromaDB)
- **What:** Vector embeddings of code chunks (classes, methods)
- **How:** sentence-transformers + cosine similarity
- **Use Case:** "Find code that does tax calculation" → returns semantically similar code
- **Limitation:** Doesn't understand structural dependencies

#### Tier 2: Structural Search (Neo4j) [Optional]
- **What:** AST-based graph of code relationships (class → method → field)
- **How:** Tree-sitter parses C#, builds dependency graph
- **Use Case:** "After finding `TaxCalculator`, find all usages and callers"
- **Limitation:** Requires schema design per language

**Combined Approach:**
1. Semantic search finds initial candidates (fast, fuzzy)
2. Structural search expands to related code (precise, exhaustive)
3. Developer reviews and prunes the context at HITL gate

**Result:** LLM gets _relevant_ code, not a dump of the entire repo.

---

### 2.3 AST-Based Code Chunking (Not Naive Line Splitting)

Many RAG systems chunk code by token count or line numbers. We use **Abstract Syntax Tree parsing**:

```python
# Instead of this (naive):
chunks = code.split('\n\n')  # Bad: splits mid-function

# We do this (AST-aware):
chunker = CodeChunker()
chunks = chunker.chunk_file('Order.cs')
# Returns: [
#   {"type": "class", "name": "Order", "code": "...", "line_range": [1, 50]},
#   {"type": "method", "name": "AddItem", "code": "...", "line_range": [20, 35]},
#   ...
# ]
```

**Why?**
- **Semantic Boundaries:** Never splits a method or class in half
- **Contextual Metadata:** Preserves namespace, class hierarchy, method signatures
- **Better Retrieval:** Embedding "complete units" improves semantic matching

We use `tree-sitter` (battle-tested parser) + C# grammar. Fallback to line-based chunking if parsing fails.

---

### 2.4 Containerized QA (Docker Isolation)

Generated code is **never executed on the host**. All tests run in ephemeral Docker containers:

```python
def _run_docker_tests(self, repo_path: str, staged_changes: Dict[str, str]) -> Dict:
    # 1. Copy repo to temp directory
    # 2. Apply staged changes
    # 3. Spin up container with dotnet SDK
    # 4. Run: dotnet test --logger trx
    # 5. Parse results, extract coverage
    # 6. Destroy container
```

**Why?**
- **Security:** AI-generated code can't access host filesystem, network, or secrets
- **Reproducibility:** Same environment every time (no "works on my machine")
- **Multi-Language:** Swap Docker image (`mcr.microsoft.com/dotnet/sdk:8.0` → `python:3.9`)

---

### 2.5 Local LLM First (Privacy + Speed)

We defaulted to **Ollama + CodeLlama 13B** instead of cloud APIs (OpenAI, Anthropic):

**Trade-offs:**
| Aspect | Ollama (Local) | OpenAI GPT-4 (Cloud) |
|--------|---------------|---------------------|
| **Privacy** | ✅ Code never leaves machine | ❌ Sends to external API |
| **Speed** | ⚡ <2s for small prompts | 🐢 5-10s (network + queue) |
| **Quality** | 🟡 Good for code, weaker for planning | ✅ Superior reasoning |
| **Cost** | ✅ Free (one-time GPU cost) | 💰 $0.03/1K tokens |

**Strategy Going Forward:**
- **Local LLM** for code generation (privacy-sensitive)
- **Cloud LLM** for task decomposition/planning (less sensitive, needs reasoning)

This is a **multi-LLM architecture** where we route tasks based on requirements.

---

## 3. What We Built (Technical Implementation)

### 3.1 Core Components

| Module | Purpose | Key Tech |
|--------|---------|----------|
| `orchestrator.py` | Generator-based workflow controller | Python generators, bidirectional yield |
| `llm_wrapper.py` | LLM abstraction (Ollama client) | Requests library, prompt templates |
| `rag_index.py` | Hybrid semantic + structural search | ChromaDB, Neo4j (optional), sentence-transformers |
| `qa_adapter.py` | Containerized test execution + static analysis | Docker SDK, regex parsers for test results |
| `code_chunker.py` | AST-based C# parsing and chunking | tree-sitter, tree-sitter-c-sharp |
| `jira_client.py` | Ticket fetch, status update, PR linking | JIRA REST API |
| `github_client.py` | Branch creation, commit, push, PR creation | PyGithub + GitPython |
| `streamlit_app.py` | HITL UI with approval gates | Streamlit, session state management |

### 3.2 Workflow Stages

```
1. Intent Distillation
   ├─ LLM breaks down ticket into 3-5 atomic tasks
   └─ HITL Gate: Developer approves/modifies task list

2. Context Retrieval (per task)
   ├─ Semantic search (ChromaDB) finds relevant code
   ├─ Structural search (Neo4j) expands dependencies [optional]
   └─ HITL Gate: Developer selects which files to include

3. Plan Generation
   ├─ LLM creates implementation plan per task
   └─ HITL Gate: Developer reviews plan

4. Code Generation
   ├─ LLM generates code using approved context
   ├─ Optionally generates tests + docs
   └─ HITL Gate: Developer reviews code diff

5. QA Validation
   ├─ Static analysis (linting, style checks)
   ├─ Docker test execution (unit + integration)
   ├─ Coverage analysis
   └─ HITL Gate: Developer reviews QA results

6. GitOps
   ├─ Create feature branch
   ├─ Commit changes
   ├─ Push to remote
   ├─ Create PR
   └─ Link to JIRA ticket

7. Complete
   └─ PR URL + summary displayed
```

**Every arrow with "HITL Gate" is a `yield` in the orchestrator.**

---

## 4. Demo Use Case: SCRUM-4 (Tax Calculation)

**Scenario:** Add tax calculation logic to existing `Order` class in a C# ASP.NET project (eShopOnWeb, 400+ files).

### What the System Did:

1. **Decomposed the ticket** into:
   - Locate `Order.cs` and add `TaxRate` property
   - Create `TaxCalculator.cs` utility
   - Update `OrderService.CalculateTotal()` to apply tax
   - Generate unit tests for tax edge cases

2. **Retrieved context** from RAG:
   - Found `Order.cs` (semantic: "order total calculation")
   - Found `OrderService.cs` (structural: depends on Order)
   - Found `PriceCalculator.cs` (semantic: "price math")

3. **Generated code**:
   - Added `decimal TaxRate` property to `Order`
   - Created `TaxCalculator` with regional tax rules
   - Modified `CalculateTotal()` to call `TaxCalculator.Apply()`
   - Generated 6 unit tests (valid rates, 0%, negative, boundary)

4. **QA Validation**:
   - ✅ Static analysis passed (no style violations)
   - ✅ All tests passed (100% coverage of new code)
   - ✅ No security issues (Bandit scan)

5. **GitOps**:
   - Created branch `feature/SCRUM-4-tax-calculation`
   - Committed 4 files (Order.cs, TaxCalculator.cs, OrderService.cs, OrderTests.cs)
   - Pushed to GitHub
   - Created PR with description
   - Linked PR to JIRA ticket

**Time:** <10 minutes (vs. 1-2 hours manual)

---



