import os
from typing import Any

from rank_bm25 import BM25Okapi

from app.llm import generate_answer
from app.store import Store


def retrieve_chunks(question: str, chunks: list[dict[str, Any]], k: int = 5) -> list[dict[str, Any]]:
    """
    Retrieve top-k chunks using BM25 ranking.
    Returns chunks with scores.
    """
    if not chunks:
        return []
    
    # Tokenize corpus and query
    corpus = [chunk["text"] for chunk in chunks]
    tokenized_corpus = [doc.lower().split() for doc in corpus]
    tokenized_query = question.lower().split()
    
    # Build BM25 index and search
    bm25 = BM25Okapi(tokenized_corpus)
    scores = bm25.get_scores(tokenized_query)
    
    # Pair chunks with scores and sort
    scored_chunks = []
    for i, score in enumerate(scores):
        scored_chunks.append({
            **chunks[i],
            "score": float(score),
        })
    
    # Sort by score descending and return top-k
    scored_chunks.sort(key=lambda x: x["score"], reverse=True)
    return scored_chunks[:k]


def build_extractive_answer(chunks: list[dict[str, Any]], question: str) -> str:
    """
    Build an extractive answer from the top chunks.
    Returns the most relevant sentences from the top chunks.
    """
    if not chunks:
        return "I couldn't find relevant information to answer your question."
    
    # Take the top 3 chunks and extract key sentences
    top_chunks = chunks[:3]
    
    sentences = []
    for i, chunk in enumerate(top_chunks, 1):
        text = chunk["text"]
        # Simple sentence extraction: take first 2-3 sentences
        chunk_sentences = text.split(". ")[:2]
        for sent in chunk_sentences:
            sent = sent.strip()
            if sent and len(sent) > 20:
                sentences.append(f"[{i}] {sent}.")
    
    if not sentences:
        return f"Based on the documentation: {top_chunks[0]['text'][:200]}..."
    
    return " ".join(sentences[:5])


async def retrieve_and_answer(repo: str, question: str, k: int, store: Store) -> dict[str, Any]:
    """
    Retrieve relevant chunks and generate an answer with citations.
    """
    # Get chunks for the repository
    chunks = store.get_repo_chunks(repo)
    
    if not chunks:
        return {
            "answer": f"No documentation indexed for {repo}",
            "citations": [],
        }
    
    # Retrieve top-k chunks
    top_chunks = retrieve_chunks(question, chunks, k)
    
    if not top_chunks:
        return {
            "answer": "I couldn't find relevant information to answer your question.",
            "citations": [],
        }
    
    # Prepare citations
    citations = []
    for i, chunk in enumerate(top_chunks):
        # Truncate snippet to reasonable length
        snippet = chunk["text"][:300]
        if len(chunk["text"]) > 300:
            snippet += "..."
        
        citations.append({
            "path": chunk["path"],
            "url": chunk["url"],
            "snippet": snippet,
            "score": chunk["score"],
        })
    
    # Generate answer
    llm_api_key = os.getenv("LLM_API_KEY")
    llm_base_url = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1")
    llm_model = os.getenv("LLM_MODEL", "gpt-4o-mini")
    
    if llm_api_key:
        # Generate answer using LLM
        answer = await generate_answer(
            question=question,
            chunks=top_chunks,
            api_key=llm_api_key,
            base_url=llm_base_url,
            model=llm_model,
        )
    else:
        # Fallback to extractive answer
        answer = build_extractive_answer(top_chunks, question)
    
    return {
        "answer": answer,
        "citations": citations,
    }
