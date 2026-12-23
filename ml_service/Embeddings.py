import math
from typing import List

from fastembed import TextEmbedding

MODEL_NAME = "BAAI/bge-small-en-v1.5"
_model: TextEmbedding | None = None


def _get_model() -> TextEmbedding:
    global _model
    if _model is None:
        _model = TextEmbedding(model_name=MODEL_NAME)
    return _model


def embed_query(text: str) -> List[float]:
    """Embed a search/lookup query using FastEmbed's query_embed."""
    vec = next(_get_model().query_embed([text]))
    return [float(x) for x in vec]


def embed_passage(text: str) -> List[float]:
    """Embed a canonical stored idea using FastEmbed's passage_embed."""
    vec = next(_get_model().passage_embed([text]))
    return [float(x) for x in vec]


def cosine_similarity(vec_a: List[float], vec_b: List[float]) -> float:
    """Compute cosine similarity between two equal-length vectors."""
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)
