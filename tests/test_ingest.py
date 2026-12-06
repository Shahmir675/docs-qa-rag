import pytest

from app.ingest import chunk_text, parse_github_url


def test_parse_github_url_standard():
    owner, repo = parse_github_url("https://github.com/fastapi/typer")
    assert owner == "fastapi"
    assert repo == "typer"


def test_parse_github_url_with_git():
    owner, repo = parse_github_url("https://github.com/psf/requests.git")
    assert owner == "psf"
    assert repo == "requests"


def test_parse_github_url_with_trailing_slash():
    owner, repo = parse_github_url("https://github.com/python/cpython/")
    assert owner == "python"
    assert repo == "cpython"


def test_parse_github_url_invalid():
    with pytest.raises(ValueError, match="Invalid GitHub URL"):
        parse_github_url("https://gitlab.com/owner/repo")


def test_chunk_text_simple():
    text = "This is a test. " * 100
    chunks = chunk_text(text, "test.md", chunk_size=50, overlap=10)
    
    assert len(chunks) > 0
    for chunk in chunks:
        words = chunk.split()
        assert len(words) <= 50


def test_chunk_text_with_paragraphs():
    text = """# Introduction

This is the first paragraph with some content.

This is the second paragraph with more content.

This is the third paragraph."""
    
    chunks = chunk_text(text, "test.md", chunk_size=20, overlap=5)
    
    assert len(chunks) > 0
    assert all(len(chunk.strip()) > 0 for chunk in chunks)


def test_chunk_text_empty():
    chunks = chunk_text("", "test.md")
    assert len(chunks) == 0


def test_chunk_text_single_word():
    chunks = chunk_text("Hello", "test.md")
    assert len(chunks) == 1
    assert chunks[0] == "Hello"


@pytest.mark.asyncio
async def test_ingest_repo_mocked(mocker):
    from app.ingest import ingest_repo
    from app.store import Store
    
    # Mock discover_docs to return a list of files
    mocker.patch(
        "app.ingest.discover_docs",
        return_value=["README.md", "docs/guide.md"],
    )
    
    # Mock fetch_github_file to return sample content
    async def mock_fetch(owner, repo, path, token):
        return f"# Documentation for {path}\n\nThis is sample content."
    
    mocker.patch("app.ingest.fetch_github_file", side_effect=mock_fetch)
    
    # Create a temporary store
    import tempfile
    with tempfile.TemporaryDirectory() as tmpdir:
        store = Store(data_dir=tmpdir)
        
        result = await ingest_repo("https://github.com/test/repo", store)
        
        assert result["repo"] == "test/repo"
        assert result["files_indexed"] == 2
        assert result["chunks_created"] > 0
        
        # Verify data was saved
        chunks = store.get_repo_chunks("test/repo")
        assert len(chunks) > 0
        assert all("path" in c for c in chunks)
        assert all("text" in c for c in chunks)
        assert all("url" in c for c in chunks)
