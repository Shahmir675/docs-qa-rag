# 📚 docs-qa-rag

**Ask questions about open-source project documentation and get cited answers.**

A FastAPI-based RAG (Retrieval-Augmented Generation) system that indexes GitHub repository documentation and answers questions with proper citations. Built for [MLH Global Hack Week: Open Source Week](https://ghw.mlh.io/) with [Grok Build](https://www.cursor.com/blog/grok).

![Screenshot](docs/screenshot.png)

## 🎯 Why?

Open-source documentation is often scattered across README files, `/docs` directories, and various Markdown files. Finding specific information can be time-consuming. This tool:

- **Indexes** documentation from any public GitHub repository
- **Retrieves** relevant sections using BM25 ranking (no API keys required)
- **Answers** questions with citations linking back to source files
- **Optionally** generates natural language answers using any OpenAI-compatible LLM

## ✨ Features

- 🚀 **Zero-dependency retrieval**: Works out-of-the-box with BM25 ranking
- 🔗 **Citation tracking**: Every answer includes clickable GitHub links to source files
- 🤖 **Optional LLM integration**: Connect any OpenAI-compatible API for better answers
- 💾 **Persistent storage**: Indexed repos survive restarts (SQLite/JSON-backed)
- 🎨 **Clean UI**: Single-page interface with no build step required
- 🧪 **Fully tested**: Comprehensive test suite with mocked network calls
- 🐳 **Docker ready**: One-command deployment

## 🚀 Quickstart

### Local Setup

1. **Clone and install**

```bash
git clone https://github.com/yourusername/docs-qa-rag.git
cd docs-qa-rag

# Create virtual environment
python3.11 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

2. **Configure (optional)**

```bash
cp .env.example .env
# Edit .env to add GITHUB_TOKEN (for higher rate limits) or LLM credentials
```

3. **Run**

```bash
uvicorn app.main:app --reload
```

4. **Open** [http://localhost:8000](http://localhost:8000)

### Docker Setup

```bash
docker build -t docs-qa-rag .
docker run -p 8000:8000 -v $(pwd)/data:/app/data docs-qa-rag
```

Access the app at [http://localhost:8000](http://localhost:8000)

## 🔧 Configuration

Environment variables (all optional):

| Variable | Description | Default |
|----------|-------------|---------|
| `GITHUB_TOKEN` | GitHub personal access token for higher API rate limits | None |
| `LLM_API_KEY` | API key for OpenAI-compatible endpoint | None |
| `LLM_BASE_URL` | Base URL for LLM API | `https://api.openai.com/v1` |
| `LLM_MODEL` | Model name to use | `gpt-4o-mini` |
| `DATA_DIR` | Directory to store indexed data | `./data` |

**Note**: Without `LLM_API_KEY`, the system uses extractive answers from retrieved chunks. This works great for most queries!

## 📡 API Usage

### Index a repository

```bash
curl -X POST http://localhost:8000/ingest \
  -H "Content-Type: application/json" \
  -d '{"repo_url": "https://github.com/fastapi/typer"}'
```

**Response:**
```json
{
  "repo": "fastapi/typer",
  "files_indexed": 12,
  "chunks_created": 87,
  "message": "Successfully indexed 12 files from fastapi/typer"
}
```

### Ask a question

```bash
curl -X POST http://localhost:8000/ask \
  -H "Content-Type: application/json" \
  -d '{
    "repo": "fastapi/typer",
    "question": "How do I create a CLI command?",
    "k": 5
  }'
```

**Response:**
```json
{
  "answer": "To create a CLI command with Typer, import typer and create an app instance...",
  "citations": [
    {
      "path": "README.md",
      "url": "https://github.com/fastapi/typer/blob/main/README.md",
      "snippet": "import typer\n\napp = typer.Typer()...",
      "score": 12.456
    }
  ],
  "repo": "fastapi/typer",
  "question": "How do I create a CLI command?"
}
```

### Other endpoints

```bash
# Health check
curl http://localhost:8000/health

# List indexed repos
curl http://localhost:8000/repos
```

## 🏗️ Architecture

```
docs-qa-rag/
├── app/
│   ├── main.py          # FastAPI app, routes, and UI
│   ├── ingest.py        # GitHub fetching and chunking logic
│   ├── retrieve.py      # BM25 retrieval and answer generation
│   ├── llm.py           # Optional LLM integration
│   └── store.py         # JSON-based persistent storage
├── tests/               # Comprehensive test suite
├── data/                # Persistent index storage (created at runtime)
└── docs/                # Screenshots and documentation
```

**Flow:**

1. **Ingest**: Fetch README + docs via GitHub API → Chunk with overlap → Store with BM25 index
2. **Retrieve**: Query → BM25 ranking → Top-k chunks
3. **Answer**: LLM-generated (with citations) OR extractive (best sentences)

## 🧪 Testing

Run the full test suite:

```bash
pytest
```

Run with coverage:

```bash
pytest --cov=app --cov-report=term-missing
```

Tests include:
- ✅ URL parsing and validation
- ✅ Text chunking logic
- ✅ BM25 retrieval ranking
- ✅ Citation integrity (no invented sources)
- ✅ API endpoints (mocked network)
- ✅ Persistent storage

## ⚠️ Limitations

- **Public repos only**: Currently supports only public GitHub repositories
- **Rate limits**: GitHub API has rate limits (60/hour without token, 5000/hour with)
- **File caps**: Limited to 100 files and 500KB per file to prevent abuse
- **Main branch**: Assumes documentation is on `main` branch
- **English-focused**: BM25 works best with English text
- **No auth**: No user authentication or multi-tenancy

## 🤝 Contributing

Pull requests welcome! Please:

1. Add tests for new features
2. Run `pytest` before submitting
3. Follow existing code style

## 📄 License

MIT License - see [LICENSE](LICENSE) file for details.

---

Built for **MLH Global Hack Week: Open Source Week** with **Grok Build** 🚀
