import os
import json
import fitz  # PyMuPDF
from typing import List, Set

# For robust RTF parsing - install with: pip install striprtf
try:
    from striprtf.striprtf import rtf_to_text
    HAS_STRIPRTF = True
except ImportError:
    HAS_STRIPRTF = False

class FileSystemTracker:
    def __init__(self, tracking_file: str = "processed_files.json"):
        self.tracking_file = tracking_file
        self.processed: Set[str] = self._load()

    def _load(self) -> Set[str]:
        if os.path.exists(self.tracking_file):
            try:
                with open(self.tracking_file, 'r') as f:
                    return set(json.load(f))
            except json.JSONDecodeError:
                return set()
        return set()

    def save(self):
        with open(self.tracking_file, 'w') as f:
            json.dump(list(self.processed), f, indent=2)

    def is_processed(self, file_path: str) -> bool:
        # Normalize path to ensure consistency
        return os.path.normpath(file_path) in self.processed

    def mark_processed(self, file_path: str):
        self.processed.add(os.path.normpath(file_path))
        self.save()

def _strip_rtf_fallback(rtf_text):
    """Fallback regex-based RTF stripper (used if striprtf not installed)."""
    import re
    # Remove control words (\word or \word123)
    text = re.sub(r'\\([a-z]+)(-?\d+)? ?', '', rtf_text)
    # Remove braces
    text = re.sub(r'[{}]+', '', text)
    # Decode common escape sequences
    text = re.sub(r"\\'([0-9a-fA-F]{2})", lambda m: chr(int(m.group(1), 16)), text)
    return text.strip()

def read_document(file_path: str) -> str:
    """Reads content from various file types (PDF, RTF, TXT, MD)."""
    ext = os.path.splitext(file_path)[1].lower()
    text = ""
    try:
        if ext == '.pdf':
            doc = fitz.open(file_path)
            for page in doc:
                text += page.get_text()
        elif ext == '.rtf':
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                raw_rtf = f.read()
            if HAS_STRIPRTF:
                text = rtf_to_text(raw_rtf)
            else:
                print("Warning: striprtf not installed. Using fallback RTF parser. Install with: pip install striprtf")
                text = _strip_rtf_fallback(raw_rtf)
        elif ext in ['.txt', '.md', '.markdown']:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                text = f.read()
        else:
            print(f"Unsupported file type: {ext}")
            return ""
    except Exception as e:
        print(f"Error reading {file_path}: {e}")
        return ""
    return text

def get_document_files(directory: str) -> List[str]:
    """Recursively gets all supported document files in a directory."""
    supported_exts = {'.pdf', '.rtf', '.txt', '.md'}
    doc_files = []
    for root, _, files in os.walk(directory):
        for file in files:
            if os.path.splitext(file)[1].lower() in supported_exts:
                doc_files.append(os.path.join(root, file))
    return doc_files
