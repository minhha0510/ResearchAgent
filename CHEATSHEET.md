# Research Agent Cheat Sheet

> Keep this handy! A quick reference for controlling your knowledge growth workflow.

## The 5 Modes (in order of workflow)

| Mode | What It Does | Command |
|------|--------------|---------|
| `planning` | Create research questions & ontology | `--mode planning` |
| `ingest` | Read documents → build knowledge graph | `--mode ingest --input_dir "path"` |
| `synthesis` | Generate a research report | `--mode synthesis` |
| `audit` | Find gaps, tensions, weak evidence | `--mode audit` |
| `search` | Generate search queries to fill gaps | `--mode search` |

---

## Quick Commands

### Start a New Research Project
```powershell
python ResearchAgent/run_agent.py --llm gemini --mode planning
# Interactive: enter topic, context, and questions
```

### OR Load from a Markdown File
```powershell
python ResearchAgent/run_agent.py --llm gemini --mode planning --plan_file "my_questions.md"
```

### Ingest Documents
```powershell
python ResearchAgent/run_agent.py --llm gemini --mode ingest --input_dir "Reference documents"
```

### Ingest NEW Documents Only (skip already processed)
```powershell
# Same command! It automatically skips files already in processed_files.json
python ResearchAgent/run_agent.py --llm gemini --mode ingest --input_dir "Reference documents/Gap1"
```

### Run an Audit
```powershell
python ResearchAgent/run_agent.py --llm gemini --mode audit
```

### Add Your Own Focus to the Audit
```powershell
python ResearchAgent/run_agent.py --llm gemini --mode audit --focus "Check if VA vs Medicare populations differ"
```

### Generate Search Queries (after audit)
```powershell
python ResearchAgent/run_agent.py --llm gemini --mode search
# Outputs: search_queries.json + search_queries.md
```

### Generate Final Report
```powershell
python ResearchAgent/run_agent.py --llm gemini --mode synthesis
```

---

## Key Files in `data/`

| File | Purpose | When Updated |
|------|---------|--------------|
| `research_plan.json` | Your questions, ontology, rules | After `--mode planning` |
| `knowledge_graph.yaml` | All concepts and their relationships | After `--mode ingest` |
| `processed_files.json` | Which files have been ingested | After `--mode ingest` |
| `audit_result.json` | Gaps, tensions, epistemic status | After `--mode audit` |
| `search_queries.md` | Human-readable search queries | After `--mode search` |
| `final_report.md` | Synthesized research report | After `--mode synthesis` |
| `synthesis_checkpoint.json` | **Progress backup during synthesis** | After each question |

---

## The Knowledge Growth Loop

```
┌──────────────────────────────────────────┐
│  1. PLANNING        → research_plan.json │
│         ↓                                │
│  2. INGEST          → knowledge_graph    │
│         ↓                                │
│  3. AUDIT           → find gaps          │
│         ↓                                │
│  4. SEARCH          → get queries        │
│         ↓                                │
│  5. HUMAN           → fetch new docs     │
│         ↓                                │
│  └────────────────→ BACK TO STEP 2       │
└──────────────────────────────────────────┘
```

---

## Understanding Consensus Level

| If consensus... | It means... |
|-----------------|-------------|
| Goes UP | More questions are answerable, fewer gaps |
| Goes DOWN | New info revealed new unknowns (this is good!) |
| Stays same | Incremental progress, no major discoveries |

**A drop in consensus after adding documents often means you discovered "unknown unknowns"** - things you didn't know you didn't know. This is healthy epistemic growth!

---

## Tips

1. **Backup before major changes**: Copy your `data/` folder before big ingestion runs
2. **Limit test runs**: Use `--limit 2` to test with just 2 files first
3. **Organize gap docs**: Put documents for specific gaps in subfolders like `Gap1/`, `Gap2/`
4. **Check what's processed**: Look at `processed_files.json` to see what's been ingested
5. **Compare audits**: Save old `audit_result.json` to a subfolder before re-running

---

## If Something Goes Wrong

| Problem | Solution |
|---------|----------|
| Graph is too large/messy | Delete `knowledge_graph.yaml`, clear `processed_files.json`, re-ingest strategically |
| Wrong files processed | Edit `processed_files.json` to remove paths, re-run ingest |
| Need to start over | Delete all files in `data/` except `research_plan.json` |
| **Synthesis crashed mid-way** | Check `synthesis_checkpoint.json` - your progress is saved! |

---

## Recovering from Synthesis Crash

If synthesis fails, your progress is saved in `data/synthesis_checkpoint.json`:

```json
{
  "completed_questions": 5,  // ← 5 of 7 questions done
  "total_questions": 7,
  "detailed_sections": "...", // ← All completed synthesis
  "status": "in_progress"
}
```

**To recover**: The file contains all synthesized content. You can manually extract it.

---

## Prompting Future LLMs to Avoid Common Issues

When working with AI coding assistants on Windows, include these in your initial prompt:

```markdown
## Development Environment Notes
- **OS**: Windows (PowerShell)
- **Encoding**: Always use `encoding='utf-8'` in file operations
- **Separators**: Use `os.path.join()` not hardcoded slashes
- **Incremental saves**: For any long-running API processes, save progress after each step to avoid data loss

## Code Quality Requirements
- Add fallback/recovery mechanisms for expensive operations
- Checkpoint intermediate results for multi-step processes
- Handle Unicode characters in all file I/O
```

**Key phrase to include**: *"For any operation that calls external APIs or takes more than a few seconds, implement incremental checkpointing so that partial progress is saved and can be recovered."*

