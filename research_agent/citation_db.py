import json
import os
from typing import Dict, Any, List, Optional
import hashlib

class CitationManager:
    def __init__(self, db_file: str = "citation_db.json"):
        self.db_file = db_file
        self.citations: Dict[str, Any] = self._load()

    def _load(self) -> Dict[str, Any]:
        if os.path.exists(self.db_file):
            try:
                with open(self.db_file, 'r') as f:
                    return json.load(f)
            except Exception as e:
                print(f"Error loading citation DB: {e}")
                return {}
        return {}

    def save(self):
        with open(self.db_file, 'w') as f:
            json.dump(self.citations, f, indent=2)

    def add_paper(self, title: str, authors: List[str] = None, year: str = None, link: str = None) -> str:
        """Adds a paper and returns its Citation Key."""
        # Check if already exists by title
        for key, data in self.citations.items():
            if data['title'].lower() == title.lower():
                return key

        # Generate Key (e.g., FirstAuthorYear or Hash)
        # Using Hash for uniqueness and simplicity, or AuthorYear if available
        # Fallback to Title Hash
        key = hashlib.md5(title.encode()).hexdigest()[:8]
        if authors and year:
             author_last = authors[0].split()[-1]
             key = f"{author_last}{year}"
             # Ensure uniqueness
             counter = 0
             base_key = key
             while key in self.citations:
                 counter += 1
                 key = f"{base_key}{counter}"

        self.citations[key] = {
            "title": title,
            "authors": authors or [],
            "year": year or "n.d.",
            "link": link or ""
        }
        self.save()
        return key

    def get_citation(self, key: str) -> Optional[Dict[str, Any]]:
        return self.citations.get(key)
    
    def get_all_keys(self) -> List[str]:
        return list(self.citations.keys())
