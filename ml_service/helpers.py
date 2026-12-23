import re


def content_to_text(content) -> str:
    """
    Normalize LangChain message content to a plain string.

    Some models return a list of content blocks, e.g.
    [{"type": "text", "text": "..."}], instead of a string.
    Non-text blocks (thinking / reasoning) are skipped.
    """
    if isinstance(content, str):
        return content

    if isinstance(content, list):
        parts = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict) and block.get("type") == "text":
                parts.append(block.get("text", ""))
        return "".join(parts)

    return str(content)


def strip_think(text) -> str:
    """
    Remove <think>...</think> blocks if the model produces them.
    Accepts a string or LangChain content (list of blocks).
    """
    text = content_to_text(text)

    return re.sub(
        r"<think>.*?</think>",
        "",
        text,
        flags=re.DOTALL,
    ).strip()


def extract_integer(text) -> int:
    """
    Extract the first integer from an LLM response.
    """
    match = re.search(r"\d+", content_to_text(text))

    if not match:
        return 0

    return int(match.group())


def count_direct_competitors(analysis: str) -> int:
    """
    Count numbered items under "DIRECT COMPETITORS:" directly from the text.
    Small local models are unreliable at counting, so this avoids an LLM call.
    """
    m = re.search(
        r"DIRECT COMPETITORS:?(.*?)(?:RELATED PRODUCTS|IRRELEVANT RESULTS|$)",
        analysis,
        flags=re.DOTALL | re.IGNORECASE,
    )

    if not m:
        return 0

    section = m.group(1).strip()

    if re.match(r"none\b", section, flags=re.IGNORECASE):
        return 0

    return len(
        re.findall(r"^\s*\d+[.)]\s+\S", section, flags=re.MULTILINE)
    )
