"""Check that the embedder, reranker and chat model servers answer."""

import sys

from robodocs.llm import ModelSettings, build_model_clients
from robodocs.rag.generation.prompting import PromptSet

QUESTION = "How do I write a launch file in Python?"
PASSAGES = ["A launch file starts several nodes at once.", "MuJoCo steps the simulation."]


def chat_answers(client):
    if not client.is_healthy():
        raise RuntimeError("no answer from the chat model server")
    return True


def main():
    prompts = PromptSet()
    clients = build_model_clients(
        ModelSettings.from_env(),
        query_instruction=prompts.query_instruction,
        rerank_instruction=prompts.rerank_instruction,
    )
    checks = {
        "embed": lambda: len(clients.embedder.embed_query(QUESTION)),
        "rerank": lambda: [round(s, 3) for s in clients.reranker.score(QUESTION, PASSAGES)],
        "chat": lambda: chat_answers(clients.chat),
    }
    failed = False
    for name, check in checks.items():
        try:
            print(f"{name}: ok {check()}")
        except Exception as error:
            failed = True
            print(f"{name}: FAILED {type(error).__name__}: {error}")
    clients.close()
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
