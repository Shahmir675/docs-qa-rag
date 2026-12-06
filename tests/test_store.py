import json
import tempfile
from pathlib import Path

from app.store import Store


def test_store_initialization():
    with tempfile.TemporaryDirectory() as tmpdir:
        store = Store(data_dir=tmpdir)
        assert store.data_dir == Path(tmpdir)
        assert store.index_file == Path(tmpdir) / "index.json"
        assert store.list_repos() == []


def test_store_save_and_get_repo():
    with tempfile.TemporaryDirectory() as tmpdir:
        store = Store(data_dir=tmpdir)
        
        chunks = [
            {"path": "file1.md", "text": "content 1", "url": "http://example.com/file1.md", "chunk_index": 0},
            {"path": "file2.md", "text": "content 2", "url": "http://example.com/file2.md", "chunk_index": 0},
        ]
        
        store.save_repo("test/repo", chunks)
        
        retrieved = store.get_repo_chunks("test/repo")
        assert len(retrieved) == 2
        assert retrieved[0]["text"] == "content 1"
        assert retrieved[1]["text"] == "content 2"


def test_store_list_repos():
    with tempfile.TemporaryDirectory() as tmpdir:
        store = Store(data_dir=tmpdir)
        
        store.save_repo("repo1/test", [{"path": "f1.md", "text": "c1", "url": "u1", "chunk_index": 0}])
        store.save_repo("repo2/test", [{"path": "f2.md", "text": "c2", "url": "u2", "chunk_index": 0}])
        
        repos = store.list_repos()
        assert len(repos) == 2
        assert "repo1/test" in repos
        assert "repo2/test" in repos


def test_store_repo_exists():
    with tempfile.TemporaryDirectory() as tmpdir:
        store = Store(data_dir=tmpdir)
        
        assert not store.repo_exists("test/repo")
        
        store.save_repo("test/repo", [{"path": "f.md", "text": "c", "url": "u", "chunk_index": 0}])
        
        assert store.repo_exists("test/repo")


def test_store_persistence():
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create store and add data
        store1 = Store(data_dir=tmpdir)
        chunks = [{"path": "file.md", "text": "content", "url": "http://example.com/file.md", "chunk_index": 0}]
        store1.save_repo("test/repo", chunks)
        
        # Create new store instance with same directory
        store2 = Store(data_dir=tmpdir)
        
        # Data should be loaded from disk
        assert "test/repo" in store2.list_repos()
        retrieved = store2.get_repo_chunks("test/repo")
        assert len(retrieved) == 1
        assert retrieved[0]["text"] == "content"


def test_store_index_file_format():
    with tempfile.TemporaryDirectory() as tmpdir:
        store = Store(data_dir=tmpdir)
        
        chunks = [
            {"path": "f1.md", "text": "c1", "url": "u1", "chunk_index": 0},
            {"path": "f2.md", "text": "c2", "url": "u2", "chunk_index": 0},
            {"path": "f1.md", "text": "c3", "url": "u1", "chunk_index": 1},
        ]
        store.save_repo("test/repo", chunks)
        
        # Read and verify the index file format
        with open(store.index_file, "r") as f:
            index_data = json.load(f)
        
        assert "test/repo" in index_data
        assert "chunks" in index_data["test/repo"]
        assert "files_indexed" in index_data["test/repo"]
        assert "chunks_created" in index_data["test/repo"]
        
        assert index_data["test/repo"]["files_indexed"] == 2  # f1.md and f2.md
        assert index_data["test/repo"]["chunks_created"] == 3
        assert len(index_data["test/repo"]["chunks"]) == 3
