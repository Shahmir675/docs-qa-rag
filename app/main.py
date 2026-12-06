from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from app.ingest import ingest_repo
from app.retrieve import retrieve_and_answer
from app.store import Store


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.store = Store()
    yield
    

app = FastAPI(
    title="docs-qa-rag",
    description="Answer questions about open-source documentation with citations",
    version="1.0.0",
    lifespan=lifespan,
)


class IngestRequest(BaseModel):
    repo_url: str = Field(..., description="GitHub repository URL (e.g., https://github.com/owner/name)")


class IngestResponse(BaseModel):
    repo: str
    files_indexed: int
    chunks_created: int
    message: str


class AskRequest(BaseModel):
    repo: str = Field(..., description="Repository identifier (owner/name)")
    question: str = Field(..., description="Question to ask about the documentation")
    k: int = Field(5, ge=1, le=20, description="Number of chunks to retrieve")


class Citation(BaseModel):
    path: str
    url: str
    snippet: str
    score: float


class AskResponse(BaseModel):
    answer: str
    citations: list[Citation]
    repo: str
    question: str


class HealthResponse(BaseModel):
    status: str
    indexed_repos: int


class ReposResponse(BaseModel):
    repos: list[str]


@app.get("/", response_class=HTMLResponse)
async def root():
    """Serve the minimal UI."""
    html = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>docs-qa-rag</title>
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
            line-height: 1.6;
            color: #333;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            padding: 2rem;
        }
        .container {
            max-width: 900px;
            margin: 0 auto;
            background: white;
            border-radius: 12px;
            box-shadow: 0 20px 60px rgba(0,0,0,0.3);
            overflow: hidden;
        }
        .header {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 2rem;
            text-align: center;
        }
        .header h1 {
            font-size: 2.5rem;
            margin-bottom: 0.5rem;
        }
        .header p {
            font-size: 1.1rem;
            opacity: 0.95;
        }
        .content {
            padding: 2rem;
        }
        .section {
            margin-bottom: 2rem;
        }
        .section h2 {
            color: #667eea;
            margin-bottom: 1rem;
            font-size: 1.5rem;
        }
        .input-group {
            margin-bottom: 1rem;
        }
        label {
            display: block;
            margin-bottom: 0.5rem;
            font-weight: 600;
            color: #555;
        }
        input[type="text"], input[type="url"], input[type="number"] {
            width: 100%;
            padding: 0.75rem;
            border: 2px solid #e1e8ed;
            border-radius: 6px;
            font-size: 1rem;
            transition: border-color 0.3s;
        }
        input[type="text"]:focus, input[type="url"]:focus, input[type="number"]:focus {
            outline: none;
            border-color: #667eea;
        }
        button {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            border: none;
            padding: 0.75rem 2rem;
            border-radius: 6px;
            font-size: 1rem;
            font-weight: 600;
            cursor: pointer;
            transition: transform 0.2s, box-shadow 0.2s;
        }
        button:hover {
            transform: translateY(-2px);
            box-shadow: 0 4px 12px rgba(102, 126, 234, 0.4);
        }
        button:active {
            transform: translateY(0);
        }
        button:disabled {
            opacity: 0.6;
            cursor: not-allowed;
        }
        .result {
            margin-top: 1.5rem;
            padding: 1.5rem;
            background: #f8f9fa;
            border-radius: 8px;
            border-left: 4px solid #667eea;
        }
        .result h3 {
            color: #667eea;
            margin-bottom: 1rem;
        }
        .answer {
            margin-bottom: 1.5rem;
            line-height: 1.8;
        }
        .citations {
            margin-top: 1rem;
        }
        .citation {
            background: white;
            padding: 1rem;
            margin-bottom: 0.75rem;
            border-radius: 6px;
            border: 1px solid #e1e8ed;
        }
        .citation-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 0.5rem;
        }
        .citation-path {
            font-weight: 600;
            color: #667eea;
            text-decoration: none;
        }
        .citation-path:hover {
            text-decoration: underline;
        }
        .citation-score {
            font-size: 0.85rem;
            color: #666;
            background: #f0f0f0;
            padding: 0.25rem 0.5rem;
            border-radius: 4px;
        }
        .citation-snippet {
            font-size: 0.9rem;
            color: #555;
            line-height: 1.6;
            font-family: 'Courier New', monospace;
            background: #fafafa;
            padding: 0.5rem;
            border-radius: 4px;
            overflow-x: auto;
        }
        .loading {
            display: none;
            text-align: center;
            padding: 1rem;
            color: #667eea;
        }
        .loading.active {
            display: block;
        }
        .error {
            background: #fee;
            border-left-color: #e55;
            color: #c33;
        }
        .success {
            background: #efe;
            border-left-color: #5e5;
            color: #3a3;
        }
        .footer {
            text-align: center;
            padding: 1.5rem;
            color: #666;
            font-size: 0.9rem;
            border-top: 1px solid #e1e8ed;
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>📚 docs-qa-rag</h1>
            <p>Ask questions about open-source documentation with citations</p>
        </div>
        
        <div class="content">
            <div class="section">
                <h2>🔄 Ingest Repository</h2>
                <div class="input-group">
                    <label for="repoUrl">GitHub Repository URL</label>
                    <input type="url" id="repoUrl" placeholder="https://github.com/fastapi/typer" value="https://github.com/fastapi/typer">
                </div>
                <button onclick="ingestRepo()">Index Documentation</button>
                <div id="ingestLoading" class="loading">⏳ Fetching and indexing documentation...</div>
                <div id="ingestResult"></div>
            </div>
            
            <div class="section">
                <h2>❓ Ask Question</h2>
                <div class="input-group">
                    <label for="repo">Repository (owner/name)</label>
                    <input type="text" id="repo" placeholder="fastapi/typer" value="fastapi/typer">
                </div>
                <div class="input-group">
                    <label for="question">Question</label>
                    <input type="text" id="question" placeholder="How do I create a CLI application?">
                </div>
                <div class="input-group">
                    <label for="k">Number of chunks to retrieve (k)</label>
                    <input type="number" id="k" value="5" min="1" max="20">
                </div>
                <button onclick="askQuestion()">Get Answer</button>
                <div id="askLoading" class="loading">⏳ Retrieving and generating answer...</div>
                <div id="askResult"></div>
            </div>
        </div>
        
        <div class="footer">
            Built for MLH Global Hack Week: Open Source Week with Grok Build
        </div>
    </div>
    
    <script>
        async function ingestRepo() {
            const repoUrl = document.getElementById('repoUrl').value;
            const resultDiv = document.getElementById('ingestResult');
            const loadingDiv = document.getElementById('ingestLoading');
            
            if (!repoUrl) {
                resultDiv.innerHTML = '<div class="result error">Please enter a repository URL</div>';
                return;
            }
            
            resultDiv.innerHTML = '';
            loadingDiv.classList.add('active');
            
            try {
                const response = await fetch('/ingest', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({repo_url: repoUrl})
                });
                
                const data = await response.json();
                
                if (response.ok) {
                    resultDiv.innerHTML = `
                        <div class="result success">
                            <h3>✅ Success!</h3>
                            <p><strong>Repository:</strong> ${data.repo}</p>
                            <p><strong>Files indexed:</strong> ${data.files_indexed}</p>
                            <p><strong>Chunks created:</strong> ${data.chunks_created}</p>
                            <p>${data.message}</p>
                        </div>
                    `;
                    document.getElementById('repo').value = data.repo;
                } else {
                    resultDiv.innerHTML = `<div class="result error"><strong>Error:</strong> ${data.detail}</div>`;
                }
            } catch (error) {
                resultDiv.innerHTML = `<div class="result error"><strong>Error:</strong> ${error.message}</div>`;
            } finally {
                loadingDiv.classList.remove('active');
            }
        }
        
        async function askQuestion() {
            const repo = document.getElementById('repo').value;
            const question = document.getElementById('question').value;
            const k = parseInt(document.getElementById('k').value);
            const resultDiv = document.getElementById('askResult');
            const loadingDiv = document.getElementById('askLoading');
            
            if (!repo || !question) {
                resultDiv.innerHTML = '<div class="result error">Please enter both repository and question</div>';
                return;
            }
            
            resultDiv.innerHTML = '';
            loadingDiv.classList.add('active');
            
            try {
                const response = await fetch('/ask', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({repo, question, k})
                });
                
                const data = await response.json();
                
                if (response.ok) {
                    let citationsHtml = '';
                    if (data.citations && data.citations.length > 0) {
                        citationsHtml = '<div class="citations"><h4>📎 Citations:</h4>';
                        data.citations.forEach((citation, idx) => {
                            citationsHtml += `
                                <div class="citation">
                                    <div class="citation-header">
                                        <a href="${citation.url}" target="_blank" class="citation-path">[${idx + 1}] ${citation.path}</a>
                                        <span class="citation-score">Score: ${citation.score.toFixed(3)}</span>
                                    </div>
                                    <div class="citation-snippet">${citation.snippet}</div>
                                </div>
                            `;
                        });
                        citationsHtml += '</div>';
                    }
                    
                    resultDiv.innerHTML = `
                        <div class="result">
                            <h3>💡 Answer</h3>
                            <div class="answer">${data.answer}</div>
                            ${citationsHtml}
                        </div>
                    `;
                } else {
                    resultDiv.innerHTML = `<div class="result error"><strong>Error:</strong> ${data.detail}</div>`;
                }
            } catch (error) {
                resultDiv.innerHTML = `<div class="result error"><strong>Error:</strong> ${error.message}</div>`;
            } finally {
                loadingDiv.classList.remove('active');
            }
        }
    </script>
</body>
</html>
    """
    return HTMLResponse(content=html)


@app.get("/health", response_model=HealthResponse)
async def health():
    """Health check endpoint."""
    store: Store = app.state.store
    repos = store.list_repos()
    return HealthResponse(status="healthy", indexed_repos=len(repos))


@app.get("/repos", response_model=ReposResponse)
async def repos():
    """List all indexed repositories."""
    store: Store = app.state.store
    repo_list = store.list_repos()
    return ReposResponse(repos=repo_list)


@app.post("/ingest", response_model=IngestResponse)
async def ingest(request: IngestRequest):
    """
    Fetch and index documentation from a GitHub repository.
    """
    try:
        result = await ingest_repo(request.repo_url, app.state.store)
        return IngestResponse(
            repo=result["repo"],
            files_indexed=result["files_indexed"],
            chunks_created=result["chunks_created"],
            message=f"Successfully indexed {result['files_indexed']} files from {result['repo']}",
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/ask", response_model=AskResponse)
async def ask(request: AskRequest):
    """
    Answer a question about repository documentation with citations.
    """
    store: Store = app.state.store
    
    if request.repo not in store.list_repos():
        raise HTTPException(
            status_code=404,
            detail=f"Repository {request.repo} not indexed. Please ingest it first.",
        )
    
    try:
        result = await retrieve_and_answer(
            repo=request.repo,
            question=request.question,
            k=request.k,
            store=store,
        )
        
        citations = [
            Citation(
                path=c["path"],
                url=c["url"],
                snippet=c["snippet"],
                score=c["score"],
            )
            for c in result["citations"]
        ]
        
        return AskResponse(
            answer=result["answer"],
            citations=citations,
            repo=request.repo,
            question=request.question,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
