from rag.embeddings import generate_query_embedding
from rag.vector_store import search_vectors


def reciprocal_rank_fusion(
    vector_results,
    bm25_results,
    k=60
):
    scores = {}
    documents = {}

    # Qdrant results
    for rank, result in enumerate(vector_results):
        text = result.payload["text"]

        scores[text] = scores.get(text, 0) + 1 / (k + rank + 1)

        documents[text] = {
            "text": text,
            "page_number": result.payload["page_number"],
            "tender_id": result.payload["tender_id"]
        }

    # BM25 results
    for rank, result in enumerate(bm25_results):
        text = result["text"]

        scores[text] = scores.get(text, 0) + 1 / (k + rank + 1)

        documents[text] = result

    ranked_documents = sorted(
        documents.values(),
        key=lambda document: scores[document["text"]],
        reverse=True
    )

    return ranked_documents


def hybrid_search(
    query,
    tender_id,
    bm25_retriever,
    limit=5
):
    query_embedding = generate_query_embedding(query)

    vector_results = search_vectors(
        query_embedding,
        tender_id,
        limit=limit
    )

    bm25_results = bm25_retriever.search(
        query,
        limit=limit
    )

    results = reciprocal_rank_fusion(
        vector_results,
        bm25_results
    )

    return results[:limit]