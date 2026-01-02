# Research Agent Architecture

## System Overview
The Research Agent is a modular, skill-based system designed to intake academic papers (PDFs), extract structured knowledge (concepts, evidence), build a hierarchical Knowledge Graph, and synthesize citation-rich reports.

### File Structure
```
/
├── research_agent/       # Core Package
│   ├── agent.py          # Main Logic
│   ├── skills.py         # YAML Skill Loader
│   ├── store.py          # Vector + Graph Store
│   └── llm_client.py     # DeepSeek/Gemini Adapters
├── SKILL/                # YAML Prompt Definitions
├── data/                 # Persistent State (Graph, DB, Vector Index)
├── tests/                # Unit Tests
├── run_agent.py          # CLI Entry Point
└── ARCHITECTURE.md       # This file
```

## Core Design Principles
1.  **Skill-Based Logic**: Core logic (e.g., "Extract Atoms", "Synthesize Section") is decoupled from Python code and defined in YAML Prompts.
2.  **Epistemic Graph**: Knowledge is organized into a Graph (Themes -> Concepts -> Variables) rather than just a flat vector store.
3.  **Hybrid Retrieval**: uses both Semantic Search (Qwen3 Embeddings) and Sparse Search (BM25) for high recall and precision.
4.  **Decoupled Workflow**: "Ingestion" (slow, expensive) is separate from "Synthesis" (fast, interactive).

## Components

```mermaid
graph TD
    User[User / CLI] -->|--mode ingest| Ingest[Ingestion Pipeline]
    User -->|--mode synthesis| Synth[Synthesis Pipeline]

    subgraph "Core Components"
        LLM[LLM Client]
        Skills[SkillManager (YAML)]
        Store[VectorStore (Qwen3+FAISS)]
        Graph[KnowledgeGraph (YAML)]
        CitationDB[CitationManager (JSON)]
    end

    Ingest -->|PDFs| Utils[PDF Reader]
    Utils --> Text
    Text -->|extract_atoms| Skills
    Skills -->|JSON| AgentLogic
    AgentLogic -->|Update| Graph
    AgentLogic -->|Add| Store
    AgentLogic -->|Add| CitationDB

    Synth -->|Query| Graph
    Synth -->|Retrieve| Store
    Synth -->|synthesis_rag| Skills
    Skills -->|Report Section| Report[Final Report]
```

## Data Flow

### 1. Ingestion Phase (`ingest_batch`)
1.  **Input**: Directory of PDF files.
2.  **Check**: `FileSystemTracker` checks `data/processed_files.json`.
3.  **Read**: `read_pdf` extracts raw text.
4.  **Metadata**: `CitationManager` creates a record in `data/citation_db.json`.
5.  **Skill Execution (`extract_atoms`)**:
    *   **Input**: Raw Text.
    *   **Prompt**: Defined in `SKILL_ResearchAssistant.yaml`.
    *   **LLM Role**: Separates text into "Concept Nodes" (structure) and "Evidence Chunks" (content).
    *   **Output**: JSON.
6.  **Graph Update (`structure_graph`)**:
    *   Agent creates/merges nodes in the YAML-based Knowledge Graph (`data/knowledge_graph.yaml`).
7.  **Storage**:
    *   Evidence Chunks embedded via `sentence-transformers` (Qwen/Qwen3-Embedding-0.6B).
    *   Stored in FAISS (Dense) and BM25 (Sparse) index in `data/`.

### 2. Synthesis Phase (`synthesize_report`)
1.  **Iterate**: Loop through "Themes" in `KnowledgeGraph`.
2.  **Retrieve**: For each theme, query `VectorStore` using Theme Name + Concept keywords.
3.  **Skill Execution (`synthesis_rag`)**:
    *   **Input**: Theme, Concepts, Retrieved Evidence (Text + Citations).
    *   **Prompt**: Defined in `SKILL_ResearchWriting.yaml`.
    *   **LLM Role**: Writes a specific section of the report.
4.  **Compile**: Aggregate sections into `final_report.md`.

## The SkillManager Pattern

The agent uses a dynamic execution model to avoid hardcoding LLM logic.

### Pattern
Instead of:
```python
response = llm.generate("Please extract atoms from " + text)
```

We use:
```python
# agent.py
self.skills.run_skill("extract_atoms", citation_key=key, text=text)
```

### Abstraction
1.  **Definition**: `SKILL/*.yaml` contains the prompt templates.
2.  **Loading**: `SkillManager` reads YAMLs at startup.
3.  **Execution**:
    *   `run_skill(skill_name, **kwargs)`:
        *   Finds prompt template for `skill_name`.
        *   Injects `**kwargs` (e.g., `{text}`) into the template.
        *   Calls `llm_client.generate()`.
        *   Returns raw string (e.g., JSON or Markdown).

### Key Benefit
You can modify the **behavior** of the agent (e.g., how it extracts data, how it writes reports) by editing valid YAML files. **No Python code changes required.**
