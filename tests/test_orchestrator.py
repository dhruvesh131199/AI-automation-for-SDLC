import pytest
from orchestrator import Orchestrator
from llm_wrapper import LLMClient
from rag_index import RAGIndex


def test_orchestrator_generator_flow():
    llm = LLMClient()
    rag = RAGIndex()
    rag.add_document('a.py', 'def foo():\n    return 1')
    orchestrator = Orchestrator(llm=llm, rag=rag)

    gen = orchestrator.handle_request('create an email validator and tests', task_id='t1', profile={})
    upd = next(gen)
    assert isinstance(upd, dict) and upd.get('step_name')

    # get the hitl task list
    hitl = next(gen)
    assert hitl.get('type') == 'hitl_approve_task_list'

    # send approved tasks
    gen.send(hitl['data'])

    # Next we expect a RAG status or hitl payload
    u2 = next(gen)
    # It can be status or hitl; ensure no exception
    assert isinstance(u2, dict)
