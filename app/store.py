import json
import os
from pathlib import Path
from typing import Any


class Store:
    """Simple JSON-based persistent store for documents and chunks."""
    
    def __init__(self, data_dir: str | None = None):
        if data_dir is None:
            data_dir = os.getenv("DATA_DIR", "./data")
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.index_file = self.data_dir / "index.json"
        self._load_index()
    
    def _load_index(self):
        """Load the index from disk or create empty."""
        if self.index_file.exists():
            with open(self.index_file, "r", encoding="utf-8") as f:
                self.index = json.load(f)
        else:
            self.index = {}
    
    def _save_index(self):
        """Persist the index to disk."""
        with open(self.index_file, "w", encoding="utf-8") as f:
            json.dump(self.index, f, indent=2, ensure_ascii=False)
    
    def save_repo(self, repo: str, chunks: list[dict[str, Any]]):
        """Save chunks for a repository."""
        self.index[repo] = {
            "chunks": chunks,
            "files_indexed": len(set(c["path"] for c in chunks)),
            "chunks_created": len(chunks),
        }
        self._save_index()
    
    def get_repo_chunks(self, repo: str) -> list[dict[str, Any]]:
        """Get all chunks for a repository."""
        if repo not in self.index:
            return []
        return self.index[repo]["chunks"]
    
    def list_repos(self) -> list[str]:
        """List all indexed repositories."""
        return list(self.index.keys())
    
    def repo_exists(self, repo: str) -> bool:
        """Check if a repository is indexed."""
        return repo in self.index
