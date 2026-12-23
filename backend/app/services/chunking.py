def chunk_text(slug: str, text: str, size: int = 600) -> list[tuple[str, str]]:
    """Fixed-size character chunks with stable ids "<slug>#<n>" (assessment default: 600)."""
    if size < 1:
        raise ValueError("chunk size must be positive")
    return [(f"{slug}#{i // size}", text[i:i + size]) for i in range(0, len(text), size)]
