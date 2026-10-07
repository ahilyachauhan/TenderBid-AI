from rank_bm25 import BM25Okapi


class BM25Retriever:

    def __init__(self, chunks):
        self.chunks = chunks

        documents = [
            chunk["text"].lower().split()
            for chunk in chunks
        ]

        self.bm25 = BM25Okapi(documents)

    def search(self, query, limit=5):

        tokenized_query = query.lower().split()

        results = self.bm25.get_top_n(
            tokenized_query,
            self.chunks,
            n=limit
        )

        return results