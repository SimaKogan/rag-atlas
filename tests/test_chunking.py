import pytest

from app.chunking import chunk_text


def test_empty_text_gives_no_chunks():
    assert chunk_text("   ") == []


def test_chunks_overlap_and_cover_everything():
    words = [f"w{i}" for i in range(100)]
    chunks = chunk_text(" ".join(words), size=30, overlap=10)
    assert chunks[0].split()[-10:] == chunks[1].split()[:10]
    assert set(" ".join(chunks).split()) == set(words)


def test_invalid_overlap_rejected():
    with pytest.raises(ValueError):
        chunk_text("a b c", size=5, overlap=5)
