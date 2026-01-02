"""
Simple runner to exercise Orchestrator.handle_request with mock LLM and RAG.
Run with: python run_orchestrator_test.py
"""

import os
from dotenv import load_dotenv

load_dotenv()

from orchestrator import Orchestrator

class MockLLM:
    def generate_tasks(self, prompt):
        print("[MockLLM] generate_tasks called with prompt:\n", prompt)
        return ["Add property Email to User", "Add validation for Email"]

    def generate_code(self, instruction, context_docs=None):
        return f"// generated code for: {instruction}\n// context: {context_docs}"

class MockRAG:
    def search(self, query):
        print(f"[MockRAG] search called for query: {query}")
        return [
            {"metadata": {"filePath": "User.cs"}, "snippet": "public class User { ... }"},
            {"metadata": {"filePath": "UserValidator.cs"}, "snippet": "public class UserValidator { ... }"},
        ]


def run():
    llm = MockLLM()
    rag = MockRAG()
    orch = Orchestrator(llm, rag)

    gen = orch.handle_request("Add email support", "TICKET-1", {})

    try:
        current = next(gen)
        print("[orchestrator] ->", current)

        while True:
            # Handle HITL approvals expected by orchestrator
            if isinstance(current, dict) and current.get('type') == 'hitl_approve_task_list':
                approved_tasks = ['Add property Email to User', 'Add validation for Email']
                print("[test] sending approved tasks ->", approved_tasks)
                # The orchestrator's approval is implemented as a two-step yield:
                #   yield {..approve_task_list..}
                #   approved_tasks = (yield)
                # So we must first resume the generator to reach the inner (yield), then send the approval value.
                current = gen.send(None)  # advance to inner yield (will typically yield None)
                current = gen.send(approved_tasks)
                print("[orchestrator] ->", current)
                continue

            if isinstance(current, dict) and current.get('type') == 'hitl_review_context':
                # Approve first candidate
                chosen = {'action': 'accept', 'context': current['data'].get('context_candidates', [])[:1]}
                print("[test] approving context ->", chosen)
                current = gen.send(chosen)
                print("[orchestrator] ->", current)
                continue

            if isinstance(current, dict) and current.get('type') == 'hitl_approve_plan':
                plan = current.get('data')
                print("[test] approving plan ->", plan)
                # orchestrator expects a two-step send for plan approval (see above)
                current = gen.send(None)
                current = gen.send(plan)
                print("[orchestrator] ->", current)
                continue

            if isinstance(current, dict) and current.get('type') == 'hitl_preview_changes':
                print("[test] approving preview changes")
                # preview uses two-step approval as well
                current = gen.send(None)
                current = gen.send({'approved': True})
                print("[orchestrator] ->", current)
                continue

            # Terminal statuses: advance until generator ends
            try:
                current = next(gen)
                print("[orchestrator] ->", current)
            except StopIteration:
                print('[orchestrator] Generator finished')
                break
    except Exception as e:
        print('[orchestrator] ERROR:', e)

if __name__ == '__main__':
    run()
