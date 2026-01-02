"""Simple CLI to run the orchestrator interactively."""
import os
from dotenv import load_dotenv
from orchestrator import Orchestrator
from rag_index import RAGIndex
from llm_wrapper import LLMClient

load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), '.env'))


def main():
    print(" AI-Assisted Development CLI")
    llm = LLMClient()
    rag = RAGIndex()

    # Add a tiny sample document to show retrieval
    rag.add_document('utils.py', 'def is_email(s):\n    return "@" in s')

    orchestrator = Orchestrator(llm=llm, rag=rag)

    while True:
        try:
            intent = input('\nEnter an intent (or "quit"): ').strip()
            if not intent: continue
            if intent.lower() in ('quit', 'exit'): break

            gen = orchestrator.handle_request(intent, task_id="local-1", profile={})
            # Drive the generator: print yields and automatically "approve" HITL steps with defaults.
            update = next(gen)
            while True:
                print('\n>> UPDATE:')
                print(update)
                if isinstance(update, dict) and update.get('type', '').startswith('hitl_'):
                    # In CLI scaffold we auto-approve basic HITL requests for demo.
                    if update['type'] == 'hitl_approve_task_list':
                        response = update['data']  # accept all suggested tasks
                    elif update['type'] == 'hitl_review_context':
                        response = {'action': 'continue', 'context': update['data'].get('context_candidates', [])[:1]}
                    elif update['type'] == 'hitl_approve_plan':
                        response = update['data']  # accept
                    elif update['type'] == 'hitl_preview_changes':
                        # include only successes
                        resp = {}
                        for fp, d in update['data'].items():
                            resp[fp] = {'include': True, 'content': d.get('content', '')}
                        response = resp
                    else:
                        response = None

                    update = gen.send(response)
                    continue

                # otherwise keep consuming
                update = next(gen)

        except StopIteration as final:
            print('\nWorkflow completed. Result:')
            print(getattr(final, 'value', None))
        except Exception as e:
            print(f'Error while running workflow: {e}')


if __name__ == '__main__':
    main()
