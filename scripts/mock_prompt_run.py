"""
Run the Orchestrator with a mock LLM/RAG using a provided prompt and auto-approve HITL steps.
This is safe for testing and will print detailed output.

Usage:
    python scripts\mock_prompt_run.py
"""
import os
import sys
from dotenv import load_dotenv

load_dotenv()

# Ensure repo root (kickstart) is on sys.path so we can import orchestrator
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from orchestrator import Orchestrator


class MockLLM:
    def generate_tasks(self, prompt):
        print("[MockLLM] generate_tasks called with prompt:\n", prompt)
        # Simple decomposition for greeting prompt
        return ["Create GreetingService", "Add unit test for GreetingService"]

    def generate_code(self, instruction, context_docs=None):
        print(f"[MockLLM] generate_code called for instruction: {instruction}")
        if "GreetingService" in instruction:
            return (
                "using System;\n\nnamespace AppDemo.Services\n{\n    /// <summary>Provides greeting messages.</summary>\n    public class GreetingService\n    {\n        /// <summary>Return a greeting for the provided name.</summary>\n        public string Greet(string name) => $\"Hello, {name}!\";\n    }\n}\n"
            )
        if "unit test" in instruction.lower():
            return (
                "using Xunit;\n\nnamespace AppDemo.Tests\n{\n    public class GreetingServiceTests\n    {\n        [Fact]\n        public void Greet_ReturnsExpected()\n        {\n            var svc = new AppDemo.Services.GreetingService();\n            Assert.Equal(\"Hello, Alice!\", svc.Greet(\"Alice\"));\n        }\n    }\n}\n"
            )
        return f"// generated code for: {instruction}\n"


class MockRAG:
    def search(self, query):
        print(f"[MockRAG] search called for query: {query}")
        return [
            {"metadata": {"filePath": "AppDemo/Services/GreetingService.cs"}, "snippet": "// existing"}
        ]


def run():
    prompt = (
        "Goal: Add a very small C# service that returns greetings.\n\n"
        "Task:\n"
        "- Create file AppDemo/Services/GreetingService.cs containing a public class GreetingService with a single method:\n"
        "  public string Greet(string name) which returns $\"Hello, {name}!\".\n"
        "- Add XML documentation for the method.\n"
        "- Add a short xUnit test GreetingServiceTests.cs that verifies Greet(\"Alice\") returns \"Hello, Alice!\".\n\n"
        "Constraints:\n"
        "- Keep code minimal and target .NET 7 nullable style.\n"
        "Return: full file contents for new files and a one-line suggested commit message."
    )

    llm = MockLLM()
    rag = MockRAG()
    orch = Orchestrator(llm, rag)

    gen = orch.handle_request(prompt, "TEST-GREET", {"repo_path": os.getenv('TARGET_REPO_PATH')})

    try:
        current = next(gen)
        print("[orchestrator] ->", current)

        while True:
            if isinstance(current, dict) and current.get('type') == 'hitl_approve_task_list':
                approved_tasks = current.get('data')
                print("[test] sending approved tasks ->", approved_tasks)
                current = gen.send(None)
                current = gen.send(approved_tasks)
                print("[orchestrator] ->", current)
                continue

            if isinstance(current, dict) and current.get('type') == 'hitl_review_context':
                chosen = {'action': 'accept', 'context': current['data'].get('context_candidates', [])}
                print("[test] approving context ->", chosen)
                current = gen.send(chosen)
                print("[orchestrator] ->", current)
                continue

            if isinstance(current, dict) and current.get('type') == 'hitl_approve_plan':
                plan = current.get('data')
                print("[test] approving plan ->", plan)
                current = gen.send(None)
                current = gen.send(plan)
                print("[orchestrator] ->", current)
                continue

            if isinstance(current, dict) and current.get('type') == 'hitl_preview_changes':
                print("[test] approving preview changes")
                current = gen.send(None)
                current = gen.send({'approved': True})
                print("[orchestrator] ->", current)
                continue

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
