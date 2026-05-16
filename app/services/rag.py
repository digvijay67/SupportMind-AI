import asyncio
import hashlib
import json
import time

from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from langchain.prompts import PromptTemplate
from app.vector_store import get_collection
from app.config import settings
from app.redis_client import cache_get, cache_set
import structlog

log = structlog.get_logger()

SYSTEM_PROMPT = PromptTemplate(
    input_variables=["context", "question"],
    template="""You are a helpful customer support agent. Answer ONLY based on the \
context provided below. If the answer is not in the context, say "I don't have \
information about that in my knowledge base."

Context:
{context}

Question: {question}

Answer:""",
)

llm = ChatOpenAI(
    model="gpt-4o-mini",
    temperature=0.2,
    openai_api_key=settings.openai_api_key,
)

embeddings = OpenAIEmbeddings(
    model="text-embedding-3-small",
    openai_api_key=settings.openai_api_key,
)


async def query_rag(question: str, org_id: str, history: list[dict]) -> dict:
    cache_key = "rag:" + hashlib.sha256(f"{question}{org_id}".encode()).hexdigest()
    cached = await cache_get(cache_key)
    if cached:
        log.info("cache_hit", question=question[:60])
        return json.loads(cached) | {"cache_hit": True}

    t0 = time.monotonic()

    query_vec = await embeddings.aembed_query(question)
    collection = await get_collection(org_id)
    results = await asyncio.to_thread(
        collection.query,
        query_embeddings=[query_vec],
        n_results=settings.top_k_chunks,
        include=["documents", "metadatas", "distances"],
    )

    docs = results["documents"][0] if results["documents"] else []
    metas = results["metadatas"][0] if results["metadatas"] else []
    context = "\n\n".join(docs)

    prompt = SYSTEM_PROMPT.format(context=context, question=question)
    response = await llm.ainvoke(prompt)
    answer = response.content

    elapsed_ms = int((time.monotonic() - t0) * 1000)

    payload = {
        "answer": answer,
        "sources": [
            {"content": d[:200], "document_id": m.get("document_id")}
            for d, m in zip(docs, metas)
        ],
        "response_time_ms": elapsed_ms,
        "cache_hit": False,
    }

    await cache_set(cache_key, json.dumps(payload), ttl=settings.cache_ttl)
    log.info("rag_query_complete", ms=elapsed_ms, question=question[:60])
    return payload
