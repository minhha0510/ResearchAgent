import argparse
import os
import json
from research_agent.agent import ResearchAgent
from research_agent.llm_client import DeepSeekClient, GeminiCLIAdapter
from research_agent.utils import get_document_files, read_document
from dotenv import load_dotenv

load_dotenv()

def load_plan_from_file(file_path: str) -> dict:
    """
    Load research plan from a markdown/text file.
    
    Expected format (flexible, will be parsed by LLM):
    ---
    # Research Topic
    Your topic here
    
    ## Context (optional)
    Background context...
    
    ## Research Questions
    - Question 1
    - Question 2
    ---
    
    Returns dict with keys: topic, context, raw_input
    """
    ext = os.path.splitext(file_path)[1].lower()
    
    if ext == '.json':
        # Direct JSON plan - use as-is
        with open(file_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    
    # Read markdown/text file
    content = read_document(file_path)
    if not content:
        raise ValueError(f"Could not read file: {file_path}")
    
    # Simple parsing for common structure
    topic = ""
    context = ""
    questions_raw = content
    
    lines = content.split('\n')
    current_section = None
    topic_lines = []
    context_lines = []
    questions_lines = []
    
    for line in lines:
        line_stripped = line.strip()
        lower = line_stripped.lower()
        
        # Detect section headers
        if lower.startswith('# ') and 'topic' in lower:
            current_section = 'topic'
            continue
        elif lower.startswith('## context') or lower.startswith('# context'):
            current_section = 'context'
            continue
        elif 'question' in lower and (lower.startswith('#') or lower.startswith('##')):
            current_section = 'questions'
            continue
        elif lower.startswith('# ') and not topic:
            # First H1 without "topic" keyword - treat as topic
            topic = line_stripped.lstrip('#').strip()
            current_section = 'questions'  # Everything after is questions
            continue
        
        # Collect content based on section
        if current_section == 'topic':
            topic_lines.append(line_stripped)
        elif current_section == 'context':
            context_lines.append(line_stripped)
        elif current_section == 'questions':
            questions_lines.append(line)
    
    # Assemble
    if topic_lines:
        topic = ' '.join(topic_lines).strip()
    if context_lines:
        context = '\n'.join(context_lines).strip()
    if questions_lines:
        questions_raw = '\n'.join(questions_lines).strip()
    else:
        questions_raw = content  # Fallback: treat entire file as questions
    
    return {
        'topic': topic or "Research Topic (auto-generated)",
        'context': context,
        'raw_input': questions_raw
    }

def main():
    parser = argparse.ArgumentParser(description="Research Agent CLI")
    parser.add_argument("--input_dir", type=str, required=False, help="Directory containing PDFs (required for ingest)")
    parser.add_argument("--llm", type=str, choices=["deepseek", "gemini"], default="deepseek", help="LLM Provider")
    parser.add_argument("--mode", type=str, choices=["ingest", "synthesis", "planning", "audit", "search", "benchmark"], default="ingest", help="Operation mode")
    parser.add_argument("--limit", type=int, default=None, help="Limit number of papers to process")
    parser.add_argument("--plan_file", type=str, required=False, help="Path to markdown/text file with research questions (for planning mode)")
    parser.add_argument("--update_graph", action="store_true", help="For audit mode: update graph with epistemic status annotations")
    parser.add_argument("--focus", type=str, default="", help="For audit mode: user-specified focus areas (emergent discoveries beyond the research plan)")
    parser.add_argument("--report_file", type=str, default=None, help="For benchmark mode: path to report file to benchmark")
    parser.add_argument("--baseline_model", type=str, default="gemini-2.5-flash", help="For benchmark mode: Gemini model for internet-grounded baseline")
    
    args = parser.parse_args()

    # Setup LLM
    if args.llm == "deepseek":
        try:
            llm = DeepSeekClient()
            print("Using DeepSeek API.")
        except ValueError as e:
            print(f"Error: {e}")
            return
    else:
        llm = GeminiCLIAdapter()
        print("Using Gemini CLI.")

    # Get absolute paths based on script location (not CWD)
    # This ensures data always goes to ResearchAgent/data/ regardless of where you run from
    script_dir = os.path.dirname(os.path.abspath(__file__))
    skill_dir = os.path.join(script_dir, "SKILL")
    storage_dir = os.path.join(script_dir, "data")
    
    print(f"Storage directory: {storage_dir}")

    # Initialize Agent
    agent = ResearchAgent(llm_client=llm, skill_dir=skill_dir, storage_dir=storage_dir)

    if args.mode == "planning":
        print("\n--- Research Planning Mode ---")
        
        # Check if plan_file is provided
        if args.plan_file:
            print(f"Loading research plan from: {args.plan_file}")
            try:
                plan_data = load_plan_from_file(args.plan_file)
                
                # If it's already a complete JSON plan with target_ontology, use directly
                if 'target_ontology' in plan_data:
                    print("Found complete research plan JSON. Using directly.")
                    plan_path = os.path.join(storage_dir, "research_plan.json")
                    with open(plan_path, "w", encoding="utf-8") as f:
                        json.dump(plan_data, f, indent=2)
                    
                    # Initialize graph with ontology
                    if "target_ontology" in plan_data:
                        agent.graph.update({"themes": plan_data["target_ontology"]})
                    
                    with open(os.path.join(storage_dir, "knowledge_graph.yaml"), "w", encoding="utf-8") as f:
                        f.write(agent.graph.to_yaml())
                    
                    print(f"Plan loaded and saved to: {plan_path}")
                    return
                
                # Otherwise, parse as markdown/text
                topic = plan_data.get('topic', '')
                context = plan_data.get('context', '')
                raw_input = plan_data.get('raw_input', '')
                
            except Exception as e:
                print(f"Error loading plan file: {e}")
                return
        else:
            # Interactive mode
            print("Please provide the following details to structure the research:")
            
            topic = input("\nResearch Topic: ").strip()
            context = input("Context (optional, press Enter to skip): ").strip()
            
            print("\nEnter your Research Questions below.")
            print("You can type naturally. Press 'Enter' then 'Ctrl+Z' (Windows) or 'Ctrl+D' (Linux/Mac) to finish.")
            print("Alternatively, type 'DONE' on a new line.")
            
            raw_lines = []
            while True:
                try:
                    line = input()
                    if line.strip() == "DONE":
                        break
                    raw_lines.append(line)
                except EOFError:
                    break
            
            raw_input = "\n".join(raw_lines).strip()
        
        if not raw_input:
            print("No questions provided. Exiting.")
            return

        # Parse questions using Agent
        parsed_questions = agent.parse_input_to_questions(raw_input)
        
        print("\n--- Confirm Research Questions ---")
        for i, q in enumerate(parsed_questions, 1):
            print(f"{i}. {q}")
            
        confirm = input("\nProceed with these questions? (Y/n): ").strip().lower()
        if confirm == 'n':
            print("Operation cancelled. You can re-run and refine your input.")
            return

        # Execute Planning
        plan = agent.plan_research(topic, parsed_questions, context)
        
        if plan:
            print("\n--- Research Plan Generated ---")
            print(f"Refined Questions: {len(plan.get('refined_research_questions', []))}")
            print(f"Ontology Themes: {list(plan.get('target_ontology', {}).keys())}")
            
            # Save raw input alongside plan for future reference
            plan['original_user_input'] = raw_input
            plan_path = os.path.join(storage_dir, "research_plan.json")
            with open(plan_path, "w", encoding="utf-8") as f:
                json.dump(plan, f, indent=2)
                
            print(f"Plan saved to: {plan_path}")
            
            # Save graph with new ontology
            with open(os.path.join(storage_dir, "knowledge_graph.yaml"), "w", encoding="utf-8") as f:
                f.write(agent.graph.to_yaml())

    elif args.mode == "ingest":
        if not args.input_dir:
            print("Error: --input_dir is required for ingest mode.")
            return
        
        files = get_document_files(args.input_dir)
        print(f"Found {len(files)} documents in {args.input_dir}")
        
        if args.limit:
            files = files[:args.limit]
            print(f"Limiting to {args.limit} files.")

        agent.ingest_batch(files)
        
        # Save state
        print("Saving knowledge graph...")
        with open(os.path.join(storage_dir, "knowledge_graph.yaml"), "w", encoding="utf-8") as f:
            f.write(agent.graph.to_yaml())
        
        print("Saving vector store...")
        agent.store.save(storage_dir)

    elif args.mode == "synthesis":
        report = agent.synthesize_report()
        report_path = os.path.join(storage_dir, "final_report.md")
        with open(report_path, "w", encoding="utf-8") as f:
            f.write(report)
        print(f"\nDone! Report saved to {report_path}")

    elif args.mode == "audit":
        print("\n--- Epistemic Audit Mode ---")
        print("Audit guided by research plan from data/research_plan.json")
        audit_result = agent.audit_knowledge(
            user_focus=args.focus,
            update_graph=args.update_graph
        )
        
        if "error" not in audit_result:
            # Save audit result
            audit_path = os.path.join(storage_dir, "audit_result.json")
            with open(audit_path, "w", encoding="utf-8") as f:
                json.dump(audit_result, f, indent=2)
            print(f"\nAudit saved to: {audit_path}")
            
            # Save research backlog separately for easy access
            backlog = audit_result.get("research_backlog", [])
            if backlog:
                backlog_path = os.path.join(storage_dir, "research_backlog.json")
                with open(backlog_path, "w", encoding="utf-8") as f:
                    json.dump(backlog, f, indent=2)
                print(f"Research backlog saved to: {backlog_path}")
            
            # If graph was updated, save it
            if args.update_graph:
                graph_path = os.path.join(storage_dir, "knowledge_graph.yaml")
                with open(graph_path, "w", encoding="utf-8") as f:
                    f.write(agent.graph.to_yaml())
                print(f"Updated graph saved to: {graph_path}")

    elif args.mode == "search":
        print("\n--- Search Query Generation Mode ---")
        print("Generating targeted search queries from audit gaps...")
        
        search_result = agent.generate_search_queries()
        
        if "error" not in search_result:
            # Save search queries
            search_path = os.path.join(storage_dir, "search_queries.json")
            with open(search_path, "w", encoding="utf-8") as f:
                json.dump(search_result, f, indent=2)
            print(f"\nSearch queries saved to: {search_path}")
            
            # Also save a human-readable markdown version
            strategies = search_result.get("search_strategies", [])
            if strategies:
                md_path = os.path.join(storage_dir, "search_queries.md")
                with open(md_path, "w", encoding="utf-8") as f:
                    f.write("# Targeted Search Queries\n\n")
                    f.write("*Generated from audit gaps. Use these to find documents that fill knowledge gaps.*\n\n")
                    
                    for s in strategies:
                        f.write(f"## Gap {s.get('gap_id', '?')}: {s.get('gap_description', 'Unknown')}\n\n")
                        f.write(f"**Priority:** {s.get('priority', 'N/A')}\n")
                        f.write(f"**Blocks:** {s.get('blocks_questions', ['Unknown'])}\n\n")
                        
                        queries = s.get('queries', {})
                        f.write("### Search Queries\n\n")
                        if queries.get('pubmed'):
                            f.write(f"- **PubMed:** `{queries['pubmed']}`\n")
                        if queries.get('google_scholar'):
                            f.write(f"- **Google Scholar:** `{queries['google_scholar']}`\n")
                        if queries.get('specialized'):
                            spec = queries['specialized']
                            f.write(f"- **{spec.get('source', 'Other')}:** `{spec.get('query_or_url', '')}`\n")
                        
                        f.write(f"\n**Target Documents:** {', '.join(s.get('target_document_types', []))}\n")
                        f.write(f"\n**Tips:** {s.get('search_tips', 'None')}\n\n")
                        f.write("---\n\n")
                    
                    summary = search_result.get("batch_summary", {})
                    f.write("## Summary\n\n")
                    f.write(f"- Total gaps: {summary.get('total_gaps', len(strategies))}\n")
                    f.write(f"- High priority: {summary.get('high_priority_count', 'N/A')}\n")
                    f.write(f"- Suggested order: {summary.get('suggested_search_order', 'N/A')}\n")
                
                print(f"Human-readable version saved to: {md_path}")

    elif args.mode == "benchmark":
        print("\n--- Report Benchmark Mode ---")
        print(f"Using {args.baseline_model} for internet-grounded baseline comparison")
        
        # Determine report file to benchmark
        if args.report_file:
            report_path = args.report_file
        else:
            report_path = os.path.join(storage_dir, "final_report.md")
        
        if not os.path.exists(report_path):
            print(f"Error: Report file not found at {report_path}")
            print("Use --report_file to specify a different report.")
            return
        
        print(f"Benchmarking report: {report_path}")
        
        benchmark_result = agent.benchmark_report(
            report_path=report_path,
            baseline_model=args.baseline_model
        )
        
        if "error" not in benchmark_result:
            # Save benchmark result
            benchmark_path = os.path.join(storage_dir, "benchmark_result.json")
            with open(benchmark_path, "w", encoding="utf-8") as f:
                json.dump(benchmark_result, f, indent=2)
            print(f"\nBenchmark results saved to: {benchmark_path}")
            
            # Print summary
            print(f"\n--- Benchmark Summary ---")
            print(f"Total claims extracted: {benchmark_result.get('total_claims', 0)}")
            print(f"Claims grounded in vector store: {benchmark_result.get('grounded_claims', 0)}")
            grounding_rate = benchmark_result.get('grounding_rate', 0) * 100
            print(f"Grounding rate: {grounding_rate:.1f}%")
            print(f"Baseline overlap: {benchmark_result.get('baseline_overlap', {}).get('overlap_rate', 0) * 100:.1f}%")
        else:
            print(f"Benchmark error: {benchmark_result.get('error')}")

if __name__ == "__main__":
    main()
