# Version 2 Roadmap — AI-Powered Startup Researcher

## Overview
This document outlines the v2 upgrade plan for the AI-Powered Startup Researcher (`ml_service/`).
Current architecture:
- `ml_service/main.py`: FastAPI backend wiring, auth, and endpoints (`/demo_analyze`, etc.).
- `ml_service/graph.py`: LangGraph agent pipeline (`check_cache`, web research, competitor analysis, scoring) currently using `ChatGroq` (`openai/gpt-oss-120b`).
- `ml_service/tools.py`: Web search tools (`search_web_for_idea`).
- `ml_service/scoring.py`: Saturation and opportunity score calculations.
- `ml_service/memory.py`: SQLite-backed `idea_cache` in `ml_service/data/memory.db` (currently using `difflib.SequenceMatcher` at `0.85` threshold).

---

## Part 1: Local Model Evaluation (40 Search Queries)
**Goal:** Benchmark local Ollama models over a user-provided dataset of 40 startup idea search queries before scaling or routing.

- **Installed Local Models (`ollama list`):**
  - **Researcher:** `qwen3:1.7b` (1.4 GB)
  - **Judge:** `llama3.2:3b` (2.0 GB)
- **Approach:**
  1. Add a configurable LLM provider switch in `ml_service/graph.py` (e.g., `LLM_PROVIDER=ollama|groq`) using `ChatOllama` for `qwen3:1.7b`.
  2. Create an evaluation script (e.g., `ml_service/eval_local.py`) that loads the 40 user-provided queries.
  3. Run each query through the `qwen3:1.7b` research pipeline and record:
     - Search query generated
     - Competitors & differentiators output
     - Saturation / opportunity scores
     - Latency per query
  4. Use `llama3.2:3b` as an LLM-as-a-Judge to score each output on relevance, competitor accuracy, and differentiator quality, saving results to a structured report (JSON/CSV).

---

## Part 2: Embeddings (`ml_service/Embeddings.py`)
**Goal:** Replace string-matching similarity with dense vector embeddings for queries and results.

- **Embedding Model:** `intfloat/e5-small-v2` (via `sentence-transformers`).
- **Approach:**
  1. Create `ml_service/Embeddings.py` with a singleton/cached loader for `intfloat/e5-small-v2`.
  2. Note on `e5-small-v2` formatting: prefix queries with `"query: "` and stored documents/ideas with `"passage: "` for optimal cosine similarity.
  3. Expose helper functions:
     - `embed_query(text: str) -> list[float]`
     - `embed_passage(text: str) -> list[float]`
     - `cosine_similarity(vec_a, vec_b) -> float`
  4. Update `ml_service/memory.py` (`idea_cache` table in `memory.db`) to store serialized embedding vectors alongside `idea`, `search_query`, `result`, and `features`.

---

## Part 3: Semantic Caching (75–80% Similarity)
**Goal:** Return cached startup research results when a new query is semantically similar (75–80%+) to a previously researched idea.

- **Approach:**
  1. Update `find_similar_idea()` in `ml_service/memory.py` to compute cosine similarity between the incoming query embedding (`embed_query`) and stored idea embeddings instead of `difflib.SequenceMatcher`.
  2. Set the default similarity threshold to `0.75`–`0.80` (configurable via env var, e.g., `CACHE_SIMILARITY_THRESHOLD=0.78`).
  3. In `ml_service/graph.py` (`check_cache` node), if similarity >= threshold, short-circuit the graph and return the cached `result`, `features`, and `from_cache=True`.
  4. Backfill embeddings for any existing rows in `idea_cache` that do not yet have a stored vector.

---

## Part 4: Model Routing *(To Be Planned)*
**Goal:** Route requests between a cheaper/faster model for semantic caching & lightweight tasks and a stronger model for deep research.

- **Status:** To be planned in detail after Parts 1–3 are evaluated.
- **High-Level Direction:**
  - **Cheaper / Local Model:** Handle semantic cache checks, query normalization, or lightweight classification/re-ranking.
  - **Stronger Model:** Handle full web research synthesis, competitor extraction, and differentiator generation when there is a cache miss.
