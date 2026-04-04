import os
import logging
from typing import List, Dict, Any, Optional
from pathlib import Path
import chromadb
from chromadb.api.models.Collection import Collection
import ollama

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

class SearchEngine:
    def __init__(self, chroma_path: str, collection_name: str, embed_model: str):
        self.embed_model = embed_model
        self.chroma_client = chromadb.PersistentClient(path=chroma_path)
        
        try:
            self.collection = self.chroma_client.get_collection(name=collection_name)
        except Exception:
            logging.error(f"Collection '{collection_name}' not found. Ensure the indexer has run.")
            self.collection = None

    def _generate_query_embedding(self, query: str) -> List[float]:
        """Converts natural language query into a vector."""
        response = ollama.embeddings(
            model=self.embed_model,
            prompt=query,
            keep_alive=0
        )
        return response["embedding"]

    def execute_query(self, query_text: str, limit: int = 3) -> List[Dict[str, Any]]:
        """Performs semantic search and returns formatted results."""
        if not self.collection:
            return []

        query_vector = self._generate_query_embedding(query_text)
        
        results = self.collection.query(
            query_embeddings=[query_vector],
            n_results=limit
        )

        formatted_results = []
        # Results are returned in nested lists by ChromaDB
        if results["ids"] and results["ids"][0]:
            for i in range(len(results["ids"][0])):
                formatted_results.append({
                    "id": results["ids"][0][i],
                    "path": results["metadatas"][0][i]["file_path"],
                    "description": results["documents"][0][i],
                    "distance": results["distances"][0][i] if results["distances"] else None
                })
        
        return formatted_results

def run_search_interface():
    project_root = Path(__file__).resolve().parent.parent

    engine = SearchEngine(
        chroma_path=str(project_root / "chroma_db"),
        collection_name="screenshots",
        embed_model="nomic-embed-text"
    )

    print("\n--- Screenshot Semantic Search ---")
    print("Type 'exit' to quit.\n")

    while True:
        user_input = input("Search query: ").strip()
        
        if not user_input:
            continue
        if user_input.lower() in ["exit", "quit", "q"]:
            break

        try:
            matches = engine.execute_query(user_input)
            
            if not matches:
                print("No matching screenshots found.\n")
                continue

            print(f"\nFound {len(matches)} matches:")
            for idx, match in enumerate(matches, 1):
                print(f"{idx}. Score: {match['distance']:.4f}")
                print(f"   Path: {match['path']}")
                print(f"   Description: {match['description'][:150]}...\n")
                
        except Exception as e:
            logging.error(f"Search failed: {e}")

if __name__ == "__main__":
    run_search_interface()
