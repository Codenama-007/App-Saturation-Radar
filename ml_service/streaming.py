import json
import uuid
from typing import AsyncIterator

from chats import save_turn
from graph import content_to_text, graph
from langgraph.types import Command

# nodes whose LLM tokens are shown to the user, mapped to the field they fill
STREAMED_NODES = {
    "compare_products": "response",
    "suggest_features": "features",
}


def _line(event: dict) -> str:
    return json.dumps(event) + "\n"


def _error_detail(error: Exception) -> str:
    message = str(error).lower()

    name = type(error).__name__.lower()

    if "429" in message or "rate limit" in message or "ratelimit" in name:
        return "The AI service is busy right now. Please try again in a moment."

    if "401" in message or "invalid api key" in message or "authentication" in name:
        return "The AI service is not set up correctly on the server."

    if "connect" in message or "timeout" in message or "503" in message or "unavailable" in message:
        return "The AI service is unavailable. Please try again shortly."

    return "Analysis failed. Please try again."


async def stream_radar(
    idea: str,
    user_id: int,
    chat_id: int | None = None,
    thread_id: str | None = None,
    resume: str | None = None,
    model: str | None = None,
) -> AsyncIterator[str]:
    """Run the graph, yield one JSON event per line, and save the answer at the end."""
    state = {
        "idea": idea,
        "model": model,
        "search_query": "",
        "products": [],
        "web_results": [],
        "result": "",
        "features": "",
        "scoring": {},
        "from_cache": False,
    }
    from_cache = False
    # the finished text of each part, kept so it can be saved once the run is done
    collected = {"response": "", "features": "", "scoring": {}, "search_query": ""}

    resolved_thread_id = thread_id or (
        f"user-{user_id}-chat-{chat_id}" if chat_id is not None else f"user-{user_id}-{uuid.uuid4().hex}"
    )
    config = {"configurable": {"thread_id": resolved_thread_id}}
    graph_input = Command(resume=resume) if (resume is not None and thread_id) else state

    yield _line({"type": "start", "idea": idea, "thread_id": resolved_thread_id})

    try:
        async for mode, chunk in graph.astream(graph_input, config=config, stream_mode=["updates", "messages"]):
            if mode == "messages":
                message, meta = chunk
                field = STREAMED_NODES.get(meta.get("langgraph_node"))
                text = content_to_text(message.content)

                if field and text:
                    yield _line({"type": "token", "field": field, "text": text})
                continue

            for node, update in chunk.items():
                if node == "__interrupt__":
                    payload = update[0].value if isinstance(update, (list, tuple)) and update else update
                    yield _line({"type": "interrupt", "thread_id": resolved_thread_id, "data": payload})
                    return
                update = update or {}
                yield _line({"type": "step", "node": node})

                # a cache hit returns the saved text in one piece
                if node == "check_cache" and update.get("from_cache"):
                    from_cache = True
                    collected["response"] = update.get("result", "")
                    collected["features"] = update.get("features", "")
                    collected["search_query"] = update.get("search_query", "")
                    if collected["search_query"]:
                        yield _line({"type": "query", "search_query": collected["search_query"]})
                    yield _line({"type": "text", "field": "response", "text": collected["response"]})
                    yield _line({"type": "text", "field": "features", "text": collected["features"]})

                elif node == "generate_query":
                    collected["search_query"] = update.get("search_query", "")
                    if collected["search_query"]:
                        yield _line({"type": "query", "search_query": collected["search_query"]})

                # the finished node output replaces the streamed text, minus any <think> blocks
                elif node == "compare_products":
                    collected["response"] = update.get("result", "")
                    yield _line({"type": "text", "field": "response", "text": collected["response"]})

                elif node == "suggest_features":
                    collected["features"] = update.get("features", "")
                    yield _line({"type": "text", "field": "features", "text": collected["features"]})

                elif node == "calculate_scores":
                    collected["scoring"] = update.get("scoring", {})
                    yield _line({"type": "scoring", "data": collected["scoring"]})

    except Exception as error:
        # the HTTP status is already 200 here, so the error travels as an event
        # a failed analysis is not saved
        print(f"[stream error] {error}")
        yield _line({"type": "error", "detail": _error_detail(error)})
        return

    saved = False
    try:
        chat_id = save_turn(
            user_id=user_id,
            chat_id=chat_id,
            question=collected["search_query"] or idea,
            response=collected["response"],
            features=collected["features"],
            scoring=collected["scoring"],
            from_cache=from_cache,
        )
        saved = True
    except Exception as error:
        print(f"[save error] {error}")

    yield _line(
        {
            "type": "done",
            "idea": idea,
            "search_query": collected["search_query"],
            "from_cache": from_cache,
            "chat_id": chat_id,
            "thread_id": resolved_thread_id,
            "saved": saved,
        }
    )