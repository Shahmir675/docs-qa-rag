import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client():
    from app.main import app
    with TestClient(app) as client:
        yield client


def test_health_endpoint(client):
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert "indexed_repos" in data


def test_repos_endpoint_empty(client):
    response = client.get("/repos")
    assert response.status_code == 200
    data = response.json()
    assert "repos" in data
    assert isinstance(data["repos"], list)


def test_root_endpoint_returns_html(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert b"docs-qa-rag" in response.content
    assert b"Ingest Repository" in response.content


@pytest.mark.asyncio
async def test_ingest_endpoint_mocked(client, mocker):
    # Mock the ingest_repo function
    async def mock_ingest(repo_url, store):
        return {
            "repo": "test/repo",
            "files_indexed": 5,
            "chunks_created": 25,
        }
    
    mocker.patch("app.main.ingest_repo", side_effect=mock_ingest)
    
    response = client.post(
        "/ingest",
        json={"repo_url": "https://github.com/test/repo"}
    )
    
    assert response.status_code == 200
    data = response.json()
    assert data["repo"] == "test/repo"
    assert data["files_indexed"] == 5
    assert data["chunks_created"] == 25
    assert "message" in data


def test_ingest_endpoint_invalid_url(client):
    response = client.post(
        "/ingest",
        json={"repo_url": "not-a-valid-url"}
    )
    
    # Should return 500 with error detail
    assert response.status_code == 500


def test_ask_endpoint_repo_not_indexed(client):
    response = client.post(
        "/ask",
        json={
            "repo": "nonexistent/repo",
            "question": "What is this?",
            "k": 5
        }
    )
    
    assert response.status_code == 404
    assert "not indexed" in response.json()["detail"].lower()


@pytest.mark.asyncio
async def test_ask_endpoint_mocked(client, mocker):
    # Mock store to return that repo exists
    async def mock_retrieve(repo, question, k, store):
        return {
            "answer": "This is a test answer [1]",
            "citations": [
                {
                    "path": "README.md",
                    "url": "https://github.com/test/repo/blob/main/README.md",
                    "snippet": "Test content",
                    "score": 10.5,
                }
            ],
        }
    
    mocker.patch("app.main.retrieve_and_answer", side_effect=mock_retrieve)
    
    # Mock the store's list_repos to include our test repo
    def mock_list_repos(self):
        return ["test/repo"]
    
    from app.store import Store
    mocker.patch.object(Store, "list_repos", mock_list_repos)
    
    response = client.post(
        "/ask",
        json={
            "repo": "test/repo",
            "question": "What is this?",
            "k": 5
        }
    )
    
    assert response.status_code == 200
    data = response.json()
    assert data["repo"] == "test/repo"
    assert data["question"] == "What is this?"
    assert len(data["answer"]) > 0
    assert len(data["citations"]) > 0
    assert data["citations"][0]["path"] == "README.md"


def test_ask_endpoint_validation(client):
    # Missing required field
    response = client.post(
        "/ask",
        json={
            "repo": "test/repo",
            # missing question
            "k": 5
        }
    )
    assert response.status_code == 422
    
    # Invalid k value
    response = client.post(
        "/ask",
        json={
            "repo": "test/repo",
            "question": "What?",
            "k": 100  # exceeds max of 20
        }
    )
    assert response.status_code == 422
