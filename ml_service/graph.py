from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from helpers import content_to_text  # noqa: F401 (re-exported for streaming.py)
from nodes import (
    calculate_scores,
    check_cache,
    compare_products,
    confirm_intent,
    discover_and_classify,
    evaluate_research,
    generate_query,
    investigate_competitors,
    route_after_cache,
    route_after_intent,
    route_after_research,
    save_to_cache,
    suggest_features,
    understand_intent,
)
from schemas import AppState

# LANGGRAPH
workflow = StateGraph(AppState)

workflow.add_node("check_cache", check_cache)
workflow.add_node("understand_intent", understand_intent)
workflow.add_node("confirm_intent", confirm_intent)
workflow.add_node("generate_query", generate_query)
workflow.add_node("discover_and_classify", discover_and_classify)
workflow.add_node("investigate_competitors", investigate_competitors)
workflow.add_node("evaluate_research", evaluate_research)
workflow.add_node("compare_products", compare_products)
workflow.add_node("calculate_scores", calculate_scores)
workflow.add_node("suggest_features", suggest_features)
workflow.add_node("save_to_cache", save_to_cache)

# GRAPH EDGES
workflow.add_edge(START, "check_cache")

workflow.add_conditional_edges(
    "check_cache",
    route_after_cache,
    {
        "cached": END,
        "fresh": "understand_intent",
    },
)

workflow.add_edge("understand_intent", "confirm_intent")
workflow.add_conditional_edges(
    "confirm_intent",
    route_after_intent,
    {
        "confirmed": "generate_query",
        "revise": "understand_intent",
    },
)

workflow.add_edge("generate_query", "discover_and_classify")
workflow.add_edge("discover_and_classify", "investigate_competitors")
workflow.add_edge("investigate_competitors", "evaluate_research")
workflow.add_conditional_edges(
    "evaluate_research",
    route_after_research,
    {
        "continue": "investigate_competitors",
        "done": "compare_products",
    },
)
workflow.add_edge("compare_products", "calculate_scores")
workflow.add_edge("calculate_scores", "suggest_features")
workflow.add_edge("suggest_features", "save_to_cache")
workflow.add_edge("save_to_cache", END)

# COMPILE
graph = workflow.compile(checkpointer=MemorySaver())

# GRAPH VISUALIZATION
if __name__ == "__main__":
    png_data = graph.get_graph().draw_mermaid_png()

    with open("langgraph_workflow.png", "wb") as f:
        f.write(png_data)

    print("Graph image saved as langgraph_workflow.png")
