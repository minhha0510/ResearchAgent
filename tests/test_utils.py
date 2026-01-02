import unittest
import os
import sys

# Add the project directory to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from research_agent.utils import read_document, get_document_files

class TestUtils(unittest.TestCase):
    def setUp(self):
        # Create temporary files for testing
        self.test_dir = "test_temp"
        if not os.path.exists(self.test_dir):
            os.makedirs(self.test_dir)
        
        self.txt_file = os.path.join(self.test_dir, "test.txt")
        with open(self.txt_file, "w") as f:
            f.write("Hello Text")
            
        self.md_file = os.path.join(self.test_dir, "test.md")
        with open(self.md_file, "w") as f:
            f.write("# Hello Markdown")
            
        self.rtf_file = os.path.join(self.test_dir, "test.rtf")
        with open(self.rtf_file, "w") as f:
            f.write(r"{\rtf1\ansi Hello RTF}")

    def tearDown(self):
        # Cleanup temporary files
        for f in [self.txt_file, self.md_file, self.rtf_file]:
            if os.path.exists(f):
                os.remove(f)
        if os.path.exists(self.test_dir):
            os.rmdir(self.test_dir)

    def test_read_document_txt(self):
        content = read_document(self.txt_file)
        self.assertEqual(content, "Hello Text")

    def test_read_document_md(self):
        content = read_document(self.md_file)
        self.assertEqual(content, "# Hello Markdown")

    def test_read_document_rtf(self):
        content = read_document(self.rtf_file)
        self.assertEqual(content, "Hello RTF")

    def test_get_document_files(self):
        files = get_document_files(self.test_dir)
        self.assertEqual(len(files), 3)
        self.assertTrue(any(f.endswith(".txt") for f in files))
        self.assertTrue(any(f.endswith(".md") for f in files))
        self.assertTrue(any(f.endswith(".rtf") for f in files))

if __name__ == "__main__":
    unittest.main()
