import pytest

from app.services.chunking import chunk_text


def test_chunk_text_splits_text():
    chunks = chunk_text("ABCDEFGHIJ", chunk_size=4, overlap=1)
    assert chunks == ["ABCD", "DEFG", "GHIJ"]


def test_chunk_text_empty_text():
    empty_text = chunk_text("", 10, 2)
    assert empty_text == []


def test_chunk_text_invalid_chunk_size():
    with pytest.raises(ValueError):
        chunk_text("ABCDEFGHIJ", chunk_size=0, overlap=1)


def test_chunk_text_invalid_overlap():
    with pytest.raises(ValueError):
        chunk_text("ABCDEFGHIJ", chunk_size=4, overlap=4)


def test_chunk_text_final_short_chunk():
    final_short_chunk = chunk_text("ABCDEFGHI", chunk_size=5, overlap=2)
    assert final_short_chunk == ["ABCDE", "DEFGH", "GHI"]
