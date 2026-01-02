# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

ResearchAgent is a Python-based AI research assistant that automates academic literature analysis and knowledge synthesis. It uses a skill-based architecture where LLM prompts are defined declaratively in YAML files, separated from the Python orchestration logic.

**Key Technologies**: DeepSeek/Gemini LLMs, FAISS (dense vector search), BM25 (sparse search), sentence-transformers (Qwen3-Embedding-0.6B)

## Running the Agent

```bash
# Install dependencies (no setup.py/pyproject.toml)
pip install requests pyyaml python-dotenv faiss-cpu sentence-transformers rank-bm25 pymupdf striprtf

# Set API key in .env file
DEEP_SEEK_API_KEY=your_key_here

# Entry point
python run_agent.py --llm [deepseek|gemini] --mode [planning|ingest|synthesis|audit|search|benchmark] [options]
```

### Operational Modes

| Mode | Command | Purpose |
|------|---------|---------|
| planning | `--mode planning [--plan_file FILE]` | Create research questions & ontology |
| ingest | `--mode ingest --input_dir PATH [--limit N]` | Parse docs → extract atoms → build graph |
| synthesis | `--mode synthesis` | Generate citation-rich research report |
| audit | `--mode audit [--focus TEXT] [--update_graph]` | Find gaps, tensions, weak evidence |
| search | `--mode search` | Generate targeted search queries from gaps |
| benchmark | `--mode benchmark --report_file PATH` | Verify claim grounding & accuracy |

### Running Tests

```bash
python -m pytest tests/
```

## Architecture

### Core Components

1. **ResearchAgent** (`agent.py`) - Main orchestrator with methods for each operational mode. Handles checkpointing during synthesis for crash recovery.

2. **SkillManager** (`skills.py`) - Loads YAML prompt templates from `SKILL/` directory and executes them via LLM. Skills include: `extract_atoms`, `structure_graph`, `synthesis_rag`, `epistemic_monitor`, `generate_search_queries`, `extract_claims`.

3. **VectorStore** (`store.py`) - Hybrid retrieval combining FAISS dense embeddings (384-dim) with BM25 sparse search.

4. **KnowledgeGraph** (`store.py`) - YAML-based hierarchical structure following a 4-layer hierarchy: Backbone → Concept → Important Detail → Arbitrary Detail.

5. **LLMClient** (`llm_client.py`) - Abstract base with DeepSeekClient (API) and GeminiCLIAdapter (subprocess) implementations.

### Data Flow

**Ingestion**: PDF/docs → `read_document()` → LLM `extract_atoms` → JSON nodes/evidence → `structure_graph` updates YAML → `store.add()` embeds chunks

**Synthesis**: Research questions → query graph for concepts → query store for evidence → LLM `synthesis_rag` per question → checkpoint after each → assemble final report with citations

### Key Design Decisions

- **Declarative Skills**: All LLM prompts in `SKILL/*.yaml` files. Modify prompts without touching Python code.
- **Incremental Checkpointing**: Synthesis saves progress after each question to `synthesis_checkpoint.json` for crash recovery.
- **4-Layer Hierarchy**: Knowledge organized as Backbone (why important) → Concept (what is it) → Important Detail → Arbitrary Detail. See `SKILL/Ingestion_rules.md`.

### Persistent State Files (in `data/`)

- `research_plan.json` - Questions, ontology, ingestion rules
- `knowledge_graph.yaml` - Hierarchical concept structure
- `citation_db.json` - Paper metadata & references
- `vector_store.index` + `vector_store_docs.pkl` - FAISS index and document chunks
- `processed_files.json` - Tracking which files have been ingested
- `synthesis_checkpoint.json` - Recovery point for synthesis

## Debugging

- **Graph issues**: Delete `knowledge_graph.yaml` and clear entries from `processed_files.json`, then re-ingest
- **Synthesis crash**: Check `synthesis_checkpoint.json` for recovery state
- **Missing API key**: Add to `.env` file
