from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    VectorParams,
    PointStruct,
    Filter,
    FieldCondition,
    MatchValue
)

import uuid


COLLECTION_NAME = "tender_documents"


client = QdrantClient(
    path="data/qdrant"
)


def create_collection():

    existing_collections = [
        collection.name
        for collection in client.get_collections().collections
    ]

    if COLLECTION_NAME not in existing_collections:

        client.create_collection(
            collection_name=COLLECTION_NAME,
            vectors_config=VectorParams(
                size=384,
                distance=Distance.COSINE
            )
        )


def store_chunks(chunks, embeddings, tender_id):

    points = []

    for chunk, embedding in zip(chunks, embeddings):

        point = PointStruct(
            id=str(uuid.uuid4()),
            vector=embedding,
            payload={
                "tender_id": tender_id,
                "page_number": chunk["page_number"],
                "text": chunk["text"]
            }
        )

        points.append(point)

    client.upsert(
        collection_name=COLLECTION_NAME,
        points=points
    )


def search_vectors(query_embedding, tender_id, limit=5):

    results = client.query_points(
        collection_name=COLLECTION_NAME,
        query=query_embedding,
        query_filter=Filter(
            must=[
                FieldCondition(
                    key="tender_id",
                    match=MatchValue(value=tender_id)
                )
            ]
        ),
        limit=limit
    )

    return results.points