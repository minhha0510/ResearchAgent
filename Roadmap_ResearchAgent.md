# Whiteboard Roadmap: Building a Scalable Research Assistant Agent

## Overall Vision and Goal
Our long-term vision is to create a highly competent, AI-powered research assistant that mimics a diligent human researcher. This agent will systematically process academic papers and sources to build a comprehensive, nuanced understanding of a research field. It emphasizes depth over superficial summaries, focusing on hierarchical knowledge structures (backbone themes → key concepts → supporting details) to reveal connections, contradictions, causal links, and gaps in the literature.

**Core Goal**: Enable users to input research queries and batches of papers (or fetch them automatically), then generate thorough, citation-rich reports that evolve iteratively as more data is added. This addresses the limitations of generic LLM summaries by enforcing structured protocols for insight extraction and synthesis, ensuring academic rigor, traceability via citations, and scalability for large-scale literature reviews. Ultimately, it should produce outputs suitable for academic writing (e.g., LaTeX-formatted reports with BibTeX references), helping researchers accelerate discovery without losing nuance.

## What We Are Trying to Build
We are developing a lightweight, framework-free Python-based agent called `ResearchAssistantAgent`. This is a modular tool for automated literature analysis, starting small but designed for expansion. Key features include:
- **Insight Extraction**: Thoroughly analyze individual papers or batches, pulling out hierarchical insights (not just summaries) with attention to methodologies, evidence, nuances, and contradictions.
- **Citation Management**: Programmatically generate and maintain accurate references (e.g., in LaTeX/BibTeX format) tied to sources, ensuring every claim is traceable.
- **Synthesis and Hierarchical Knowledge Building**: Aggregate insights across papers/batches into a knowledge graph that structures information hierarchically, evaluating connections (e.g., causal, conflicting) to form a "complete view" of the field.
- **Iterative Processing**: Handle inputs in batches, refining the knowledge graph and report progressively as more papers are added, simulating iterative research deepening.

This agent models a research assistant who:
- Diligently reads each paper (fetching full text where possible).
- Extracts structured insights per a user-defined protocol.
- Synthesizes across sources, highlighting big-picture "backbone" elements, underlying concepts, and granular details.
- Outputs a report with embedded citations and a bibliography.

## Specifications for This Build (Current Scope)
We've scaled down from broader agent frameworks to a minimal, dependency-light implementation (using only `requests`, `yaml`, `dotenv`). The focus is on core functionality without external libraries like LangChain, ensuring longevity in a fast-moving space.

### Key Components and Specs:
- **Declarative Protocol (`protocol.yaml`)**: A YAML file defines prompts for steps like extraction and synthesis. This allows easy customization without code changes. Current prompts enforce hierarchical output (Backbone → Concepts → Details) with emphasis on depth, nuances, and connections.
- **Programmatic Tools**:
  - Fetch paper content (abstracts + full text via URLs/PDFs; placeholder for PDF extraction).
  - Generate BibTeX citations automatically from metadata (potential to intgerate with Zotero)
- **Agent Workflow**:
  - **Extraction**: Chunk paper text, use LLM to extract hierarchical insights per protocol, parse into structured elements, and integrate into a knowledge graph.
  - **Synthesis**: Use LLM to connect elements across papers, update the graph, and evaluate links (e.g., strength, gaps).
  - **Reporting**: Generate a LaTeX-friendly report with hierarchical sections, inline citations (e.g., `\cite{key}`), and a bibliography.
  - Self-reflection: After synthesis, LLM suggests "next sub-queries" or "gaps to fill" for automated batch fetching.
  - Multi-modal: Handle figures/tables from papers via OCR/vision APIs.
- **Scalability Features**:
  - **Batch Processing**: Handle lists of papers (dicts with metadata like title, authors, year, URL).
  - **Iterative Runs**: Process multiple batches sequentially, accumulating insights in the shared knowledge graph for progressive refinement.
- **LLM Integration** (2 options):
    1. Using cli such as Gemini with built-in agent capability
    2. Calls to an API (e.g., OpenAI/Grok) with system prompts for depth; temperature set to 0.4 for balanced nuance. 
- **Knowledge Graph**: A simple dict structure to store hierarchy:
  - `backbone`: Major themes with descriptions and source refs.
  - `concepts`: Building blocks linked to parents, with descriptions.
  - `details`: Evidence points linked to concepts, with sources and evidence text.
  - Knowledge graph to NetworkX for visualization (e.g., export to GraphML for tools like Gephi).
- **Inputs/Outputs**:
  - Input: Query string + list(s) of paper dicts (given in the folder or fetched via Semantic Scholar API or similar).
  - Output: A string report with LaTeX markup, plus the knowledge graph for inspection/reuse.
- **Constraints**: No internet-heavy deps; focus on pure Python for control. PDF fetching is placeholder—extend with lightweight libs like PyMuPDF if needed.

This build avoids generic LLM outputs by:
- Forcing hierarchical structuring in prompts.
- Chunking text for detailed analysis.
- Iterative synthesis to build/evaluate connections explicitly.

## Current Approach
- **Dual Declarative/Programmatic**: Prompts (declarative) guide insight generation for flexibility; code (programmatic) handles fetching, parsing, graph integration, and citations for reliability.
- **ReAct-Inspired Loop (Lightweight)**: No formal framework—just sequential method calls: fetch → extract → integrate → synthesize → report.
- **Hierarchical Focus**: Every extraction parses into levels; synthesis merges and evaluates connections (e.g., "causal links between Theme A and Concept B are strong based on evidence from [sources]").
- **Example Usage**: Search papers via API, process in batches, run iteratively to simulate building a "complete view."

This keeps the code ~200 lines, modular, and easy to debug/extend.

## Target Outcomes
- **Immediate**: A functional prototype that processes 5-10 papers per batch, outputs a nuanced report (400-800 words) with accurate citations, and demonstrates hierarchical connections (e.g., "Backbone: LLM Agent Paradigms → Concept: ReAct vs. Tool-Use → Details: Efficiency gains of 20% in [cite] but contradictions in scalability [cite]").
- **Quality Metrics**: Reports should feel "thorough" — e.g., 70%+ coverage of nuances/gaps vs. generic summaries; verifiable via citations.
- **Usability**: Run via script (`run.py`) with minimal setup; outputs ready for LaTeX compilation.
- **Validation**: Test on queries like "Recent advances in LLM-based research agents" to ensure depth (e.g., identifying specific challenges like hallucination mitigation).

## Future Projects and Expansions
Future iterations should evolve this into a full ecosystem, maintaining lightweight principles while scaling capabilities:
- **Phase 2: Enhanced Fetching and Local Support**:
  - Integrate real PDF parsers (e.g., PyMuPDF) and local LLMs (Ollama) for offline use.
  - Auto-fetch papers from multiple APIs (arXiv, PubMed, Google Scholar) based on query gaps identified in synthesis.
- **Phase 3: Advanced Graph and Iteration**:

- **Phase 4: User Interaction and UI**:
  - CLI/Web interface for uploading papers, editing protocols, and viewing interactive graphs.
  - Collaborative mode: Merge graphs from multiple agents for team research.
- **Phase 5: Production-Grade**:
  - Caching/DB for large-scale (100+ papers) without recomputing.
  - Evaluation metrics: Auto-score reports for depth (e.g., via LLM judge on nuance coverage).
  - Open-source it with plugins for domain-specific protocols (e.g., bio/chem via provided tools).

The roadmap prioritizes modularity — start with core insight/synthesis, layer on automation. This ensures the agent grows into a "research co-pilot" without framework bloat, always focusing on depth and academic integrity.