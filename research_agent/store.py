import yaml
import json
import numpy as np
from typing import List, Dict, Any, Optional
import os

# Optional imports for vector store
try:
    import faiss
    FAISS_AVAILABLE = True
except ImportError:
    FAISS_AVAILABLE = False
    print("Warning: faiss not found. Vector search will be disabled or degraded.")

try:
    from rank_bm25 import BM25Okapi
    BM25_AVAILABLE = True
except ImportError:
    BM25_AVAILABLE = False
    print("Warning: rank_bm25 not found. Keyword search will be disabled.")

#Using Qwen3-0.6B embeddings

try:
    from sentence_transformers import SentenceTransformer
    SBERT_AVAILABLE = True
except ImportError:
    SBERT_AVAILABLE = False
    print("Warning: sentence-transformers not found. Semantic search disabled.")

class VectorStore:
    def __init__(self, model_name: str = "Qwen/Qwen3-Embedding-0.6B"):
        self.documents: List[Dict[str, Any]] = []
        
        # Load Model
        self.encoder = None
        self.dimension = 384 # Default fallback
        
        if SBERT_AVAILABLE:
            try:
                print(f"Loading embedding model: {model_name}...")
                self.encoder = SentenceTransformer(model_name, trust_remote_code=True)
                self.dimension = self.encoder.get_sentence_embedding_dimension()
                print(f"Model loaded. Dimension: {self.dimension}")
            except Exception as e:
                print(f"Error loading model {model_name}: {e}")
                print("Fallback to random/dummy embeddings.")

        # FAISS index
        self.index = None
        if FAISS_AVAILABLE:
            self.index = faiss.IndexFlatL2(self.dimension)
            
        # BM25
        self.bm25 = None
        
    def add(self, docs: List[Dict[str, Any]]):
        """
        Docs must have 'content', 'tags', etc.
        """
        if not docs:
            return
            
        new_docs = [d for d in docs if 'content' in d]
        self.documents.extend(new_docs)
        
        # Re-build BM25
        if BM25_AVAILABLE:
            tokenized_corpus = [doc['content'].lower().split() for doc in self.documents]
            self.bm25 = BM25Okapi(tokenized_corpus)
            
        # Add to FAISS
        if FAISS_AVAILABLE:
            all_text = [d['content'] for d in new_docs]
            embeddings = self._embed(all_text)
            if embeddings.shape[1] != self.dimension:
                # Should not happen if initialized correctly
                pass
            self.index.add(embeddings)

    def _embed(self, texts: List[str]) -> np.ndarray:
        if self.encoder:
            return self.encoder.encode(texts, convert_to_numpy=True, normalize_embeddings=True)
            
        # Fallback
        return np.random.rand(len(texts), self.dimension).astype('float32')

    def query(self, query_text: str, n_results: int = 5) -> List[Dict[str, Any]]:
        results = []
        
        # 1. BM25 Search (High precision)
        if self.bm25:
            tokenized_query = query_text.lower().split()
            bm25_scores = self.bm25.get_scores(tokenized_query)
            # Thresholding or just top K?
            top_n_indices = np.argsort(bm25_scores)[-n_results:][::-1]
            for idx in top_n_indices:
                # Arbitrary threshold to avoid complete noise
                if bm25_scores[idx] > 0.5:
                    results.append(self.documents[idx])
        
        # 2. Vector Search (High recall)
        if self.index and self.encoder:
            q_vec = self.encoder.encode([query_text], convert_to_numpy=True, normalize_embeddings=True)
            D, I = self.index.search(q_vec, n_results)
            for idx in I[0]:
                if idx >= 0 and idx < len(self.documents):
                    # Dedup
                    doc = self.documents[idx]
                    if doc not in results:
                        results.append(doc)

        # Fallback
        if not results and not self.bm25 and not self.encoder:
             results = [d for d in self.documents if query_text.lower() in d['content'].lower()][:n_results]
             
        return results[:n_results]

    def save(self, directory: str = "."):
        """Saves the store to disk."""
        import pickle
        import os
        
        # Save Documents
        with open(os.path.join(directory, "vector_store_docs.pkl"), "wb") as f:
            pickle.dump(self.documents, f)
            
        # Save FAISS Index
        if self.index:
            try:
                faiss.write_index(self.index, os.path.join(directory, "vector_store.index"))
            except Exception as e:
                print(f"Error saving FAISS index: {e}")

    def load(self, directory: str = "."):
        """Loads the store from disk."""
        import pickle
        import os
        
        doc_path = os.path.join(directory, "vector_store_docs.pkl")
        if os.path.exists(doc_path):
            with open(doc_path, "rb") as f:
                self.documents = pickle.load(f)
            # Rebuild BM25
            if BM25_AVAILABLE and self.documents:
                tokenized_corpus = [doc['content'].lower().split() for doc in self.documents if 'content' in doc]
                self.bm25 = BM25Okapi(tokenized_corpus)

        idx_path = os.path.join(directory, "vector_store.index")
        if os.path.exists(idx_path) and FAISS_AVAILABLE:
            try:
                self.index = faiss.read_index(idx_path)
            except Exception as e:
                print(f"Error loading FAISS index: {e}")


class KnowledgeGraph:
    def __init__(self):
        self.state = {"themes": {}} # Matches user spec structure

    def update(self, new_nodes: Dict[str, Any]):
        # This implementation expects the LLM to process the structure update
        # and return a FULL or PARTIAL structure.
        # Here we just merge deep dicts.
        self._deep_update(self.state, new_nodes)

    def _deep_update(self, base_dict, update_dict):
        for key, value in update_dict.items():
            if isinstance(value, dict) and key in base_dict:
                self._deep_update(base_dict[key], value)
            else:
                base_dict[key] = value

    def to_yaml(self) -> str:
        return yaml.dump(self.state, sort_keys=False)

    def load_from_yaml(self, yaml_str: str):
        try:
            data = yaml.safe_load(yaml_str)
            if data and isinstance(data, dict):
                self.state = data
        except Exception as e:
            print(f"Error loading graph from YAML: {e}")
