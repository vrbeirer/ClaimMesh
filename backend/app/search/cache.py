import hashlib

import chromadb
from chromadb.config import Settings

from app.schemas.agents import Research


class EvidenceCache:
    def __init__(self, path):
        client = chromadb.RustClient(path=str(path), settings=Settings(anonymized_telemetry=False))
        self.collection = client.get_or_create_collection("claim_evidence_scoped",
                                                           metadata={"hnsw:space": "cosine"})

    def lookup(self, scope, query, exact=False):
        doc_id = hashlib.sha256(f"{scope}\0{query}".encode()).hexdigest()
        direct = self.collection.get(ids=[doc_id], where={"scope": scope}, include=["metadatas"])
        if direct["ids"]:
            metadata = direct["metadatas"][0]
            return metadata["provider"], Research.model_validate_json(metadata["payload"])
        if exact:
            return None
        if not self.collection.count():
            return None
        result = self.collection.query(query_texts=[query], n_results=1,
                                       where={"scope": scope}, include=["metadatas", "distances"])
        if result["distances"][0] and result["distances"][0][0] <= 0.08:
            metadata = result["metadatas"][0][0]
            return metadata["provider"], Research.model_validate_json(metadata["payload"])
        return None

    def save(self, scope, query, evidence, provider):
        doc_id = hashlib.sha256(f"{scope}\0{query}".encode()).hexdigest()
        self.collection.upsert(ids=[doc_id], documents=[query],
                               metadatas=[{"scope": scope, "payload": evidence.model_dump_json(),
                                           "provider": provider}])
