"""RAG retrieval: split the docs into sections, embed them locally and search with ChromaDB.

Embeddings use Chroma's default model (all-MiniLM-L6-v2, run locally with ONNX).
No paid service is used. The first run downloads the model (~80 MB).
"""
import re
import chromadb

from src import config


def split_into_chunks(doc_id: str, text: str) -> list[dict]:
    """One chunk per '## ' section. The document title is kept in every chunk for context."""
    title = text.splitlines()[0].lstrip("# ").strip()
    sections = re.split(r"\n(?=## )", text)
    chunks = []
    for i, section in enumerate(sections[1:], start=1):   # sections[0] is the title + disclaimer
        chunks.append({
            "id": f"{doc_id}#{i}",
            "text": f"{title}\n{section.strip()}",
            "metadata": {"doc_id": doc_id, "title": title},
        })
    return chunks


def get_collection():
    client = chromadb.PersistentClient(path=str(config.CHROMA_DIR))
    return client.get_or_create_collection(config.COLLECTION_NAME, metadata={"hnsw:space": "cosine"})


def build_index() -> int:
    """(Re)build the vector index from the files in docs/. Returns the number of chunks."""
    client = chromadb.PersistentClient(path=str(config.CHROMA_DIR))
    try:
        client.delete_collection(config.COLLECTION_NAME)
    except Exception:
        pass
    collection = client.create_collection(config.COLLECTION_NAME, metadata={"hnsw:space": "cosine"})
    chunks = []
    for path in sorted(config.DOCS_DIR.glob("*.md")):
        chunks += split_into_chunks(path.stem, path.read_text(encoding="utf-8"))
    collection.add(
        ids=[c["id"] for c in chunks],
        documents=[c["text"] for c in chunks],
        metadatas=[c["metadata"] for c in chunks],
    )
    return len(chunks)


def search(query: str, k: int = config.TOP_K, doc_ids: list[str] | None = None) -> list[dict]:
    """Return the k most similar chunks with their source document and distance.
    doc_ids limits the search to some documents (used by the specialist agents)."""
    collection = get_collection()
    if collection.count() == 0:
        build_index()
        collection = get_collection()
    where = {"doc_id": {"$in": doc_ids}} if doc_ids else None
    res = collection.query(query_texts=[query], n_results=k, where=where)
    return [
        {"doc_id": meta["doc_id"], "title": meta["title"], "text": doc, "distance": round(dist, 3)}
        for doc, meta, dist in zip(res["documents"][0], res["metadatas"][0], res["distances"][0])
    ]


if __name__ == "__main__":
    print(f"Indexed {build_index()} chunks from {config.DOCS_DIR}")
