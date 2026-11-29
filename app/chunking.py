def chunk_text(text: str, size: int = 120, overlap: int = 30) -> list[str]:
    """Sliding word window. Overlap keeps facts that straddle a boundary retrievable."""
    if size <= overlap:
        raise ValueError("size must be greater than overlap")
    words = text.split()
    step = size - overlap
    chunks = []
    for start in range(0, len(words), step):
        chunks.append(" ".join(words[start : start + size]))
        if start + size >= len(words):
            break
    return chunks
