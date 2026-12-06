from typing import Any

import httpx


async def generate_answer(
    question: str,
    chunks: list[dict[str, Any]],
    api_key: str,
    base_url: str,
    model: str,
) -> str:
    """
    Generate an answer using an LLM with retrieved chunks as context.
    Uses OpenAI-compatible API.
    """
    # Build context from chunks
    context_parts = []
    for i, chunk in enumerate(chunks, 1):
        context_parts.append(f"[{i}] {chunk['text']}")
    
    context = "\n\n".join(context_parts)
    
    # Build prompt
    system_prompt = """You are a helpful assistant that answers questions about software documentation.
You will be given a question and relevant documentation excerpts numbered [1], [2], etc.

Your task:
1. Answer the question using ONLY the information provided in the documentation excerpts
2. Cite your sources using [1], [2], etc. notation
3. If the excerpts don't contain enough information to answer, say so
4. Be concise and accurate
5. Never invent information not present in the excerpts"""
    
    user_prompt = f"""Question: {question}

Documentation excerpts:
{context}

Please provide a clear answer with citations."""
    
    # Call LLM API
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.3,
        "max_tokens": 500,
    }
    
    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(
                f"{base_url.rstrip('/')}/chat/completions",
                headers=headers,
                json=payload,
            )
            
            if response.status_code == 200:
                data = response.json()
                answer = data["choices"][0]["message"]["content"]
                return answer.strip()
            else:
                # Fallback on API error
                return f"Based on the documentation: {chunks[0]['text'][:300]}..."
    except Exception:
        # Fallback on network error
        return f"Based on the documentation: {chunks[0]['text'][:300]}..."
