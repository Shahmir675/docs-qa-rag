import os
import re
from typing import Any

import httpx

from app.store import Store


MAX_FILES = 100
MAX_FILE_SIZE = 500_000  # 500KB per file
CHUNK_SIZE = 500
CHUNK_OVERLAP = 100


def parse_github_url(repo_url: str) -> tuple[str, str]:
    """
    Parse a GitHub URL into owner and repo name.
    
    Example: https://github.com/fastapi/typer -> ("fastapi", "typer")
    """
    pattern = r"github\.com/([^/]+)/([^/]+?)(?:\.git)?/?$"
    match = re.search(pattern, repo_url)
    if not match:
        raise ValueError(f"Invalid GitHub URL: {repo_url}")
    return match.group(1), match.group(2)


async def fetch_github_file(owner: str, repo: str, path: str, token: str | None = None) -> str | None:
    """Fetch a single file from GitHub."""
    headers = {}
    if token:
        headers["Authorization"] = f"token {token}"
    
    url = f"https://api.github.com/repos/{owner}/{repo}/contents/{path}"
    
    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            response = await client.get(url, headers=headers)
            if response.status_code == 200:
                data = response.json()
                if data.get("type") == "file" and data.get("download_url"):
                    content_response = await client.get(data["download_url"])
                    if content_response.status_code == 200:
                        return content_response.text
        except Exception:
            pass
    return None


async def discover_docs(owner: str, repo: str, token: str | None = None) -> list[str]:
    """
    Discover documentation files in a GitHub repository.
    Includes README and files in common doc directories.
    """
    headers = {}
    if token:
        headers["Authorization"] = f"token {token}"
    
    files_to_fetch = []
    
    # Always try to fetch README
    readme_variants = ["README.md", "README.rst", "README", "readme.md", "Readme.md"]
    for readme in readme_variants:
        files_to_fetch.append(readme)
    
    # Check common documentation directories
    doc_dirs = ["docs", "doc", "documentation"]
    
    async with httpx.AsyncClient(timeout=30.0) as client:
        for doc_dir in doc_dirs:
            try:
                url = f"https://api.github.com/repos/{owner}/{repo}/contents/{doc_dir}"
                response = await client.get(url, headers=headers)
                if response.status_code == 200:
                    items = response.json()
                    if isinstance(items, list):
                        for item in items[:MAX_FILES]:
                            if item.get("type") == "file":
                                name = item.get("name", "")
                                if name.endswith((".md", ".rst", ".txt")):
                                    files_to_fetch.append(item["path"])
            except Exception:
                continue
    
    return list(set(files_to_fetch))[:MAX_FILES]


def chunk_text(text: str, path: str, chunk_size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:
    """
    Split text into overlapping chunks.
    Tries to split on paragraph boundaries first, then sentences, then words.
    """
    # Split by paragraphs (double newline)
    paragraphs = re.split(r"\n\s*\n", text)
    
    chunks = []
    current_chunk = []
    current_length = 0
    
    for para in paragraphs:
        para = para.strip()
        if not para:
            continue
        
        words = para.split()
        para_length = len(words)
        
        if current_length + para_length <= chunk_size:
            current_chunk.extend(words)
            current_length += para_length
        else:
            if current_chunk:
                chunks.append(" ".join(current_chunk))
            
            # If paragraph is too long, split it
            if para_length > chunk_size:
                for i in range(0, para_length, chunk_size - overlap):
                    chunk_words = words[i:i + chunk_size]
                    if chunk_words:
                        chunks.append(" ".join(chunk_words))
            else:
                current_chunk = words
                current_length = para_length
    
    if current_chunk:
        chunks.append(" ".join(current_chunk))
    
    return chunks


async def ingest_repo(repo_url: str, store: Store) -> dict[str, Any]:
    """
    Fetch and index documentation from a GitHub repository.
    Returns stats about the ingestion.
    """
    owner, repo_name = parse_github_url(repo_url)
    repo_id = f"{owner}/{repo_name}"
    
    token = os.getenv("GITHUB_TOKEN")
    
    # Discover documentation files
    file_paths = await discover_docs(owner, repo_name, token)
    
    if not file_paths:
        raise ValueError(f"No documentation files found in {repo_id}")
    
    # Fetch and chunk files
    all_chunks = []
    files_indexed = 0
    
    for file_path in file_paths:
        content = await fetch_github_file(owner, repo_name, file_path, token)
        if content and len(content) <= MAX_FILE_SIZE:
            chunks = chunk_text(content, file_path)
            
            for i, chunk in enumerate(chunks):
                if chunk.strip():
                    all_chunks.append({
                        "path": file_path,
                        "chunk_index": i,
                        "text": chunk,
                        "url": f"https://github.com/{owner}/{repo_name}/blob/main/{file_path}",
                    })
            
            files_indexed += 1
    
    if not all_chunks:
        raise ValueError(f"No content could be extracted from {repo_id}")
    
    # Save to store
    store.save_repo(repo_id, all_chunks)
    
    return {
        "repo": repo_id,
        "files_indexed": files_indexed,
        "chunks_created": len(all_chunks),
    }
