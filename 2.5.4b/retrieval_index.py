"""Standalone FAISS cosine index and BM25; JSON-only, versioned embedding cache."""
from pathlib import Path
import hashlib
import json
import os
import tempfile

CACHE_VERSION = "v2-sha256"
EMBED_BATCH = 64


def cache_key(model, text):
    return hashlib.sha256(json.dumps([CACHE_VERSION, model, text],
                                     ensure_ascii=False, separators=(",", ":")).encode("utf-8")).hexdigest()


def checked_vector(value):
    import numpy as np
    try:
        vector = np.asarray(value, dtype=np.float32)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("Invalid embedding vector") from exc
    if vector.ndim != 1 or not 0 < len(vector) <= 8192 or not np.isfinite(vector).all():
        raise ValueError("Invalid embedding vector")
    if not np.isfinite(np.linalg.norm(vector)) or np.linalg.norm(vector) == 0:
        raise ValueError("Invalid embedding norm")
    return vector


class EmbeddingCache:
    """Cache public source document vectors only, not user query embeddings."""
    def __init__(self, root, model, embedder):
        self.root = Path(root) / CACHE_VERSION
        self.root.mkdir(parents=True, exist_ok=True)
        self.model, self.embedder = model, embedder

    def _read(self, text):
        path = self.root / (cache_key(self.model, text) + ".json")
        try:
            if path.stat().st_size > 400_000:
                return None
            data = json.loads(path.read_text(encoding="utf-8"))
            if data.get("key") != path.stem:
                return None
            return checked_vector(data["vector"])
        except (OSError, ValueError, TypeError, KeyError, AttributeError):
            return None

    def _write(self, text, vector):
        key = cache_key(self.model, text)
        path = self.root / (key + ".json")
        # Atomic replacement prevents half-written cached entries on interruption.
        fd, temporary = tempfile.mkstemp(prefix=".vector-", dir=self.root)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump({"key": key, "vector": vector.tolist()}, stream, allow_nan=False)
            os.replace(temporary, path)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)

    def documents(self, texts):
        unique = list(dict.fromkeys(texts))
        vectors = {text: self._read(text) for text in unique}
        missing = [text for text in unique if vectors[text] is None]
        for offset in range(0, len(missing), EMBED_BATCH):
            batch = missing[offset:offset + EMBED_BATCH]
            output = self.embedder.embed_documents(batch)
            if len(output) != len(batch):
                raise ValueError("Embedding count does not match source documents")
            checked = [checked_vector(v) for v in output]
            if len({len(v) for v in checked}) != 1:
                raise ValueError("Inconsistent embedding dimensions")
            for text, vector in zip(batch, checked):
                self._write(text, vector)
                vectors[text] = vector
        result = [vectors[t] for t in texts]
        if len({len(v) for v in result}) != 1:
            raise ValueError("Inconsistent embedding dimensions; rebuild this versioned cache")
        return result


class HybridIndex:
    def __init__(self, docs, model, cache_root, tokenizer):
        import faiss
        import numpy as np
        from rank_bm25 import BM25Okapi
        from langchain_openai import OpenAIEmbeddings

        self.docs = docs
        self.tokenizer = tokenizer
        self.embedder = OpenAIEmbeddings(model=model, max_retries=0, request_timeout=60.0)
        self.corpus = [tokenizer(doc.page_content) or ["__empty__"] for doc in docs]
        self.bm25 = BM25Okapi(self.corpus)
        cache = EmbeddingCache(cache_root, model, self.embedder)
        matrix = np.ascontiguousarray(cache.documents([d.page_content for d in docs]), dtype=np.float32)
        faiss.normalize_L2(matrix)
        self.vector_index = faiss.IndexFlatIP(matrix.shape[1])
        self.vector_index.add(matrix)

    def rankings(self, query, limit):
        import faiss
        import numpy as np

        k = min(limit, len(self.docs))
        query_vector = checked_vector(self.embedder.embed_query(query))
        if len(query_vector) != self.vector_index.d:
            raise ValueError("Query embedding dimension differs from source index")
        q = np.ascontiguousarray(query_vector.reshape(1, -1))
        faiss.normalize_L2(q)
        _, indexes = self.vector_index.search(q, k)
        semantic = [self.docs[int(i)] for i in indexes[0] if i >= 0]
        terms = self.tokenizer(query)
        scores = self.bm25.get_scores(terms)
        # Do not award lexical ranks to unrelated zero-overlap documents.
        hits = [i for i, tokens in enumerate(self.corpus) if set(terms).intersection(tokens)]
        lexical = [self.docs[i] for i in sorted(hits, key=lambda i: (-float(scores[i]), i))[:k]]
        return semantic, lexical
