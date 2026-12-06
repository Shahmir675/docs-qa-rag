import pytest

from app.retrieve import build_extractive_answer, retrieve_chunks


def test_retrieve_chunks_empty():
    result = retrieve_chunks("test question", [], k=5)
    assert result == []


def test_retrieve_chunks_basic():
    chunks = [
        {"path": "doc1.md", "text": "Python is a programming language", "url": "http://example.com/doc1.md"},
        {"path": "doc2.md", "text": "JavaScript is used for web development", "url": "http://example.com/doc2.md"},
        {"path": "doc3.md", "text": "Python programming for beginners", "url": "http://example.com/doc3.md"},
    ]
    
    result = retrieve_chunks("What is Python?", chunks, k=2)
    
    assert len(result) == 2
    assert all("score" in chunk for chunk in result)
    # Should prioritize chunks about Python
    assert "python" in result[0]["text"].lower()


def test_retrieve_chunks_ranking():
    chunks = [
        {"path": "doc1.md", "text": "FastAPI is a modern web framework", "url": "http://example.com/doc1.md"},
        {"path": "doc2.md", "text": "FastAPI framework for building APIs quickly", "url": "http://example.com/doc2.md"},
        {"path": "doc3.md", "text": "Django is a web framework", "url": "http://example.com/doc3.md"},
    ]
    
    result = retrieve_chunks("How to use FastAPI?", chunks, k=3)
    
    assert len(result) == 3
    # First two results should be about FastAPI
    assert "fastapi" in result[0]["text"].lower()
    assert "fastapi" in result[1]["text"].lower()
    # Scores should be descending
    assert result[0]["score"] >= result[1]["score"] >= result[2]["score"]


def test_build_extractive_answer_empty():
    answer = build_extractive_answer([], "test question")
    assert "couldn't find" in answer.lower()


def test_build_extractive_answer_with_chunks():
    chunks = [
        {
            "path": "doc1.md",
            "text": "FastAPI is a modern, fast web framework for building APIs with Python. It is based on standard Python type hints.",
            "url": "http://example.com/doc1.md",
            "score": 10.0,
        },
        {
            "path": "doc2.md",
            "text": "You can create a FastAPI application by importing FastAPI and creating an instance. Then define your routes using decorators.",
            "url": "http://example.com/doc2.md",
            "score": 8.0,
        },
    ]
    
    answer = build_extractive_answer(chunks, "What is FastAPI?")
    
    assert len(answer) > 0
    assert "[1]" in answer or "fastapi" in answer.lower()


@pytest.mark.asyncio
async def test_retrieve_and_answer_no_chunks():
    from app.retrieve import retrieve_and_answer
    from app.store import Store
    import tempfile
    
    with tempfile.TemporaryDirectory() as tmpdir:
        store = Store(data_dir=tmpdir)
        
        result = await retrieve_and_answer(
            repo="test/repo",
            question="What is this?",
            k=5,
            store=store,
        )
        
        assert "No documentation indexed" in result["answer"]
        assert result["citations"] == []


@pytest.mark.asyncio
async def test_retrieve_and_answer_with_chunks():
    from app.retrieve import retrieve_and_answer
    from app.store import Store
    import tempfile
    
    with tempfile.TemporaryDirectory() as tmpdir:
        store = Store(data_dir=tmpdir)
        
        # Add some test chunks
        chunks = [
            {
                "path": "README.md",
                "text": "FastAPI is a modern, fast (high-performance), web framework for building APIs with Python 3.7+ based on standard Python type hints.",
                "url": "https://github.com/test/repo/blob/main/README.md",
                "chunk_index": 0,
            },
            {
                "path": "docs/tutorial.md",
                "text": "To install FastAPI, run: pip install fastapi. You also need an ASGI server like uvicorn.",
                "url": "https://github.com/test/repo/blob/main/docs/tutorial.md",
                "chunk_index": 0,
            },
        ]
        store.save_repo("test/repo", chunks)
        
        result = await retrieve_and_answer(
            repo="test/repo",
            question="What is FastAPI?",
            k=5,
            store=store,
        )
        
        assert len(result["answer"]) > 0
        assert len(result["citations"]) > 0
        assert result["citations"][0]["path"] in ["README.md", "docs/tutorial.md"]
        assert "url" in result["citations"][0]
        assert "snippet" in result["citations"][0]
        assert "score" in result["citations"][0]


@pytest.mark.asyncio
async def test_citation_integrity():
    """Ensure citations always map to retrieved chunks."""
    from app.retrieve import retrieve_and_answer
    from app.store import Store
    import tempfile
    
    with tempfile.TemporaryDirectory() as tmpdir:
        store = Store(data_dir=tmpdir)
        
        chunks = [
            {
                "path": "file1.md",
                "text": "Content about topic A with specific details",
                "url": "https://github.com/test/repo/blob/main/file1.md",
                "chunk_index": 0,
            },
            {
                "path": "file2.md",
                "text": "Content about topic B with different information",
                "url": "https://github.com/test/repo/blob/main/file2.md",
                "chunk_index": 0,
            },
        ]
        store.save_repo("test/repo", chunks)
        
        result = await retrieve_and_answer(
            repo="test/repo",
            question="Tell me about topic A",
            k=2,
            store=store,
        )
        
        # Every citation must have a valid path that exists in our chunks
        chunk_paths = {c["path"] for c in chunks}
        for citation in result["citations"]:
            assert citation["path"] in chunk_paths
            assert citation["url"].startswith("https://github.com/")
            assert len(citation["snippet"]) > 0
            assert isinstance(citation["score"], float)
