import json
import yaml
from typing import List, Dict, Any
from .llm_client import LLMClient
from .skills import SkillManager
from .store import VectorStore, KnowledgeGraph
from .utils import read_document, FileSystemTracker
from .citation_db import CitationManager
import os

class ResearchAgent:
    def __init__(self, llm_client: LLMClient, skill_dir: str = "SKILL", storage_dir: str = "data"):
        self.llm = llm_client
        self.skills = SkillManager(llm_client, skill_dir)
        self.store = VectorStore(model_name="Qwen/Qwen3-Embedding-0.6B")
        self.graph = KnowledgeGraph()
        self.tracker = FileSystemTracker(os.path.join(storage_dir, "processed_files.json"))
        self.citation_db = CitationManager(os.path.join(storage_dir, "citation_db.json"))
        self.storage_dir = storage_dir

        if not os.path.exists(storage_dir):
            os.makedirs(storage_dir)

        # Load State if exists
        self.load_state()

    def load_state(self):
        # Load Graph
        graph_path = os.path.join(self.storage_dir, "knowledge_graph.yaml")
        if os.path.exists(graph_path):
            with open(graph_path, "r") as f:
                self.graph.load_from_yaml(f.read())
        
        # Load Vector Store
        self.store.load(self.storage_dir)

    def ingest_batch(self, file_paths: List[str]):
        """Runs the digestion phase only."""
        new_files = [f for f in file_paths if not self.tracker.is_processed(f)]
        if not new_files:
            print("No new files to process.")
            return

        # Load Research Plan if available
        plan_path = os.path.join(self.storage_dir, "research_plan.json")
        target_ontology = "No specific ontology defined. Extract broad themes."
        ingestion_rules = "No specific rules. Capture all relevant info."
        
        if os.path.exists(plan_path):
            try:
                with open(plan_path, 'r') as f:
                    plan = json.load(f)
                    if "target_ontology" in plan:
                        target_ontology = yaml.dump(plan["target_ontology"])
                    if "ingestion_rules" in plan:
                        ingestion_rules = "\n".join(plan["ingestion_rules"])
                print("Loaded Research Plan for guided ingestion.")
            except Exception as e:
                print(f"Error loading research plan: {e}")

        print(f"Processing {len(new_files)} files...")
        
        for path in new_files:
            print(f"  - Reading {path}...")
            text = read_document(path)
            if not text:
                continue
            
            # --- METADATA & CITATION ---
            # Ideally extract title/authors from PDF. For prototype, use filename.
            filename = os.path.basename(path)
            title = filename.replace(".pdf", "") 
            citation_key = self.citation_db.add_paper(title=title, link=f"file://{path}")
            print(f"    [Citation Key: {citation_key}]")

            truncated_text = text[:15000]

            print("  - Extracting atoms...")
            try:
                extraction_str = self.skills.run_skill(
                    "extract_atoms", 
                    citation_key=citation_key, 
                    text=truncated_text,
                    target_ontology=target_ontology,
                    ingestion_rules=ingestion_rules
                )
                if "```json" in extraction_str:
                    extraction_str = extraction_str.split("```json")[1].split("```")[0].strip()
                elif "```" in extraction_str:
                    extraction_str = extraction_str.split("```")[1].split("```")[0].strip()

                data = json.loads(extraction_str)
                
                if 'nodes' in data:
                    print("  - Updating structure...")
                    structure_update_str = self.skills.run_skill(
                        "structure_graph",
                        current_graph_yaml=self.graph.to_yaml(),
                        new_concepts_list=yaml.dump(data['nodes'])
                    )
                    if "```yaml" in structure_update_str:
                        structure_update_str = structure_update_str.split("```yaml")[1].split("```")[0].strip()
                    elif "```" in structure_update_str:
                        structure_update_str = structure_update_str.split("```")[1].split("```")[0].strip()
                    try:
                        new_structure = yaml.safe_load(structure_update_str)
                        if new_structure:
                            self.graph.update(new_structure)
                    except yaml.YAMLError as e:
                        print(f"Error parsing graph update: {e}")

                if 'evidence_chunks' in data:
                    print(f"  - Storing {len(data['evidence_chunks'])} chunks...")
                    self.store.add(data['evidence_chunks'])
                
                self.tracker.mark_processed(path)
                
            except Exception as e:
                print(f"Error processing {path}: {e}")

    def parse_input_to_questions(self, raw_text: str) -> List[str]:
        """Uses LLM to parse natural language input into a list of questions."""
        print("Parsing research questions...")
        response = self.skills.run_skill("extract_questions", raw_text=raw_text)
        
        # Parse JSON output
        if "```json" in response:
            response = response.split("```json")[1].split("```")[0].strip()
        elif "```" in response:
            response = response.split("```")[1].split("```")[0].strip()
            
        try:
            data = json.loads(response)
            return data.get("questions", [])
        except json.JSONDecodeError:
            print(f"Error parsing LLM response: {response}")
            return []

    def plan_research(self, topic: str, user_questions: List[str], context: str = ""):
        print(f"Planning research for: {topic}")
        
        questions_str = "\n".join([f"- {q}" for q in user_questions])
        
        strategy_str = self.skills.run_skill(
            "develop_research_strategy",
            topic=topic,
            context=context,
            user_questions=questions_str
        )
        
        # Parse output
        if "```json" in strategy_str:
            strategy_str = strategy_str.split("```json")[1].split("```")[0].strip()
        elif "```" in strategy_str:
            strategy_str = strategy_str.split("```")[1].split("```")[0].strip()
            
        try:
            plan = json.loads(strategy_str)
            
            # Save plan to disk
            plan_path = os.path.join(self.storage_dir, "research_plan.json")
            with open(plan_path, "w") as f:
                json.dump(plan, f, indent=2)
                
            # Initialize Graph with Target Ontology if present
            if "target_ontology" in plan:
                print("Initializing Knowledge Graph with Target Ontology...")
                # We overwrite or merge? Let's merge/set as base themes
                # The current graph structure expects "themes": { ... }
                # The prompt asks for "target_ontology": { "Theme Name": ... }
                # We can map this directly.
                self.graph.update({"themes": plan["target_ontology"]})
                
            return plan
        except json.JSONDecodeError as e:
            print(f"Error parsing research plan: {e}")
            return {}

    def _safe_save(self, filepath: str, content: str) -> bool:
        """
        Safely save content to file with UTF-8 encoding and fallback.
        Returns True if successful, False otherwise.
        """
        try:
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(content)
            return True
        except UnicodeEncodeError:
            # Fallback: sanitize to ASCII-compatible
            print(f"  Warning: Encoding issue, sanitizing special characters...")
            sanitized = content.encode('ascii', 'replace').decode('ascii')
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(sanitized)
            return True
        except Exception as e:
            print(f"  Error saving to {filepath}: {e}")
            return False

    def _save_checkpoint(self, checkpoint_data: dict) -> None:
        """Save synthesis checkpoint to enable recovery."""
        checkpoint_path = os.path.join(self.storage_dir, "synthesis_checkpoint.json")
        try:
            with open(checkpoint_path, 'w', encoding='utf-8') as f:
                json.dump(checkpoint_data, f, indent=2, ensure_ascii=False)
        except Exception as e:
            print(f"  Warning: Could not save checkpoint: {e}")

    def synthesize_report(self, query: str = "Research Synthesis") -> str:
        """
        Generates a research report organized by research questions.
        Includes executive summary table, detailed Q&A sections, and conclusion.
        SAVES PROGRESS INCREMENTALLY to avoid data loss.
        """
        print("Generating question-driven research report...")
        
        # Load research plan for questions
        plan_path = os.path.join(self.storage_dir, "research_plan.json")
        if not os.path.exists(plan_path):
            return "No research plan found. Run --mode planning first."
        
        with open(plan_path, 'r', encoding='utf-8') as f:
            plan = json.load(f)
        
        research_questions = plan.get("refined_research_questions", [])
        if not research_questions:
            return "No research questions found in plan."
        
        # Load audit for question coverage (if available)
        audit_path = os.path.join(self.storage_dir, "audit_result.json")
        question_coverage = []
        major_tensions = []
        if os.path.exists(audit_path):
            with open(audit_path, 'r', encoding='utf-8') as f:
                audit = json.load(f)
            question_coverage = audit.get("question_coverage", [])
            major_tensions = audit.get("audit_summary", {}).get("major_tensions", [])
        
        # Initialize checkpoint data
        checkpoint = {
            "query": query,
            "total_questions": len(research_questions),
            "completed_questions": 0,
            "detailed_sections": "",
            "all_answers": [],
            "conclusion_text": "",
            "exec_summary": ""
        }
        
        # Build report sections - generate content first, then assemble
        print("  Step 1: Synthesizing answers for each research question...")
        print(f"         (Progress saved after each question to synthesis_checkpoint.json)")
        
        for i, question in enumerate(research_questions):
            print(f"    - Synthesizing Q{i+1}/{len(research_questions)}: {question[:50]}...")
            
            # Find relevant concepts from graph
            relevant_concepts = []
            themes = self.graph.state.get("themes", {})
            for theme_name, theme_data in themes.items():
                if theme_data is None:
                    continue
                desc = theme_data.get("description", "")
                # Simple relevance check - theme description overlaps with question keywords
                if any(keyword.lower() in desc.lower() for keyword in question.split()[:5]):
                    relevant_concepts.append(theme_name)
            
            # Query vector store for evidence
            evidence = self.store.query(question, n_results=7)
            evidence_text = ""
            used_citations = set()  # Track citations for References section
            for j, ev in enumerate(evidence):
                citation_key = ev.get("tags", ["Unknown"])[0] if ev.get("tags") else "Unknown"
                used_citations.add(citation_key)
                # Enrich with full title from citation_db
                citation_info = self.citation_db.citations.get(citation_key, {})
                title = citation_info.get('title', citation_key)
                evidence_text += f"[{citation_key}] {ev.get('content', '')}\n(Source: {title})\n\n"
            
            try:
                section = self.skills.run_skill(
                    "synthesis_rag",
                    research_question=question,
                    relevant_concepts=", ".join(relevant_concepts[:10]),
                    evidence_list=evidence_text if evidence_text else "No direct evidence found."
                )
                checkpoint["detailed_sections"] += section + "\n\n"
                # Store richer summary for executive summary
                checkpoint["all_answers"].append({
                    "question_num": i + 1,
                    "question": question,
                    "answer_preview": section[:500] if section else "No answer generated."
                })
            except Exception as e:
                print(f"    Error synthesizing Q{i+1}: {e}")
                checkpoint["detailed_sections"] += f"### Question {i+1}\n\n*Error generating answer.*\n\n---\n\n"
                checkpoint["all_answers"].append({
                    "question_num": i + 1,
                    "question": question,
                    "answer_preview": "Error generating answer."
                })
            
            # INCREMENTAL SAVE after each question
            checkpoint["completed_questions"] = i + 1
            self._save_checkpoint(checkpoint)
            print(f"      ✓ Checkpoint saved ({i+1}/{len(research_questions)} questions)")
        
        # 2. Conclusion (uses synthesis outputs)
        print("  Step 2: Generating conclusion...")
        try:
            checkpoint["conclusion_text"] = self.skills.run_skill(
                "generate_conclusion",
                all_answers_summary="\n".join([f"Q{a['question_num']}: {a['question'][:100]}..." for a in checkpoint["all_answers"]]),
                major_tensions=json.dumps(major_tensions, indent=2) if major_tensions else "No major tensions identified."
            )
            self._save_checkpoint(checkpoint)
        except Exception as e:
            print(f"    Error generating conclusion: {e}")
            checkpoint["conclusion_text"] = "*Could not generate conclusion.*"
        
        # 3. Executive Summary (generated LAST, based on actual synthesis content)
        print("  Step 3: Generating executive summary based on synthesis...")
        try:
            # Build synthesis summary for executive summary
            synthesis_summary = "\n\n".join([
                f"**Q{a['question_num']}**: {a['question']}\n**Answer Preview**: {a['answer_preview'][:300]}..."
                for a in checkpoint["all_answers"]
            ])
            
            checkpoint["exec_summary"] = self.skills.run_skill(
                "generate_executive_summary",
                research_questions="\n".join([f"{i+1}. {q}" for i, q in enumerate(research_questions)]),
                synthesis_content=synthesis_summary
            )
            self._save_checkpoint(checkpoint)
        except Exception as e:
            print(f"    Error generating executive summary: {e}")
            checkpoint["exec_summary"] = "*Could not generate summary.*"
        
        # 4. Assemble final report in presentation order
        final_report = f"# Research Report: {query}\n\n"
        final_report += f"*Generated on {os.popen('date /t').read().strip()}*\n\n"
        final_report += "## Executive Summary\n\n"
        final_report += checkpoint["exec_summary"] + "\n\n"
        final_report += "---\n\n## Detailed Findings\n\n"
        final_report += checkpoint["detailed_sections"]
        final_report += "---\n\n## Conclusion\n\n"
        final_report += checkpoint["conclusion_text"] + "\n"
        
        # 5. Generate References section
        final_report += "\n---\n\n## References\n\n"
        for key, info in self.citation_db.citations.items():
            title = info.get('title', 'Unknown')
            year = info.get('year', 'n.d.')
            link = info.get('link', '')
            final_report += f"- **[{key}]** {title}. ({year}). [Link]({link})\n"
        
        # Final checkpoint marks completion
        checkpoint["status"] = "complete"
        self._save_checkpoint(checkpoint)
        print("  ✓ All checkpoints saved. Report generation complete.")
        
        return final_report

    def audit_knowledge(self, user_focus: str = "", update_graph: bool = False) -> Dict[str, Any]:
        """
        Audits the knowledge graph for gaps, contradictions, and weak evidence.
        Uses the epistemic_monitor skill, guided by the research plan.
        
        Args:
            user_focus: Optional user-specified focus areas (emergent discoveries)
            update_graph: If True, also runs update_graph_status to annotate nodes
            
        Returns:
            Dict containing question_coverage, audit_summary, epistemic_status, and research_backlog
        """
        print("\n--- Epistemic Audit ---")
        
        # Check if we have data to audit
        if not self.graph.state.get("themes"):
            print("No knowledge graph to audit. Run ingestion first.")
            return {"error": "No knowledge graph found"}
        
        # Load research plan for context
        plan_path = os.path.join(self.storage_dir, "research_plan.json")
        research_questions = "No research questions defined."
        target_ontology = "No target ontology defined."
        ingestion_rules = "No specific ingestion rules."
        
        if os.path.exists(plan_path):
            try:
                with open(plan_path, 'r') as f:
                    plan = json.load(f)
                    
                # Format research questions
                questions = plan.get("refined_research_questions", [])
                if questions:
                    research_questions = "\n".join([f"- {q}" for q in questions])
                    print(f"  Loaded {len(questions)} research questions from plan.")
                
                # Format target ontology
                ontology = plan.get("target_ontology", {})
                if ontology:
                    target_ontology = yaml.dump(ontology)
                    print(f"  Loaded {len(ontology)} ontology themes from plan.")
                
                # Format ingestion rules
                rules = plan.get("ingestion_rules", [])
                if rules:
                    ingestion_rules = "\n".join([f"- {r}" for r in rules])
                    print(f"  Loaded {len(rules)} ingestion rules from plan.")
                    
            except Exception as e:
                print(f"  Warning: Could not load research plan: {e}")
        else:
            print("  No research plan found. Using generic audit criteria.")
        
        # Handle user focus
        if user_focus:
            print(f"  User focus: {user_focus[:100]}...")
        else:
            user_focus = "None specified. Audit based on research plan only."
        
        # Gather all evidence for context
        print("Gathering evidence from vector store...")
        all_themes = list(self.graph.state.get("themes", {}).keys())
        aggregated_evidence = []
        
        for theme in all_themes:
            evidence = self.store.query(theme, n_results=3)
            for ev in evidence:
                aggregated_evidence.append({
                    "theme": theme,
                    "content": ev.get("content", ""),
                    "tags": ev.get("tags", []),
                    "study_design": ev.get("study_design", "Unknown")
                })
        
        print(f"  Found {len(aggregated_evidence)} evidence chunks across {len(all_themes)} themes.")
        
        # Run the epistemic monitor skill
        print("Running epistemic audit...")
        try:
            audit_str = self.skills.run_skill(
                "epistemic_monitor",
                research_questions=research_questions,
                target_ontology=target_ontology,
                ingestion_rules=ingestion_rules,
                user_focus=user_focus,
                current_graph_yaml=self.graph.to_yaml(),
                aggregated_evidence_json=json.dumps(aggregated_evidence, indent=2)
            )
            
            # Parse JSON output
            if "```json" in audit_str:
                audit_str = audit_str.split("```json")[1].split("```")[0].strip()
            elif "```" in audit_str:
                audit_str = audit_str.split("```")[1].split("```")[0].strip()
            
            audit_result = json.loads(audit_str)
            
            # Print summary
            summary = audit_result.get("audit_summary", {})
            print(f"\n  Consensus Level: {summary.get('consensus_level', 'Unknown')}")
            tensions = summary.get("major_tensions", [])
            if tensions:
                print(f"  Major Tensions: {len(tensions)}")
                for t in tensions[:3]:
                    print(f"    - {t.get('concept')}: {t.get('description')} [{t.get('severity')}]")
            
            backlog = audit_result.get("research_backlog", [])
            if backlog:
                print(f"\n  Research Backlog ({len(backlog)} items):")
                for item in backlog[:3]:
                    print(f"    [{item.get('priority')}] {item.get('missing_info')}")
            
            # Optionally update graph with status annotations
            if update_graph and audit_result.get("epistemic_status"):
                print("\nUpdating graph with epistemic status annotations...")
                try:
                    updated_yaml = self.skills.run_skill(
                        "update_graph_status",
                        current_graph_yaml=self.graph.to_yaml(),
                        audit_json=json.dumps(audit_result, indent=2)
                    )
                    
                    if "```yaml" in updated_yaml:
                        updated_yaml = updated_yaml.split("```yaml")[1].split("```")[0].strip()
                    elif "```" in updated_yaml:
                        updated_yaml = updated_yaml.split("```")[1].split("```")[0].strip()
                    
                    new_state = yaml.safe_load(updated_yaml)
                    if new_state:
                        self.graph.update(new_state)
                        print("  Graph updated with status annotations.")
                except Exception as e:
                    print(f"  Warning: Could not update graph status: {e}")
            
            return audit_result
            
        except Exception as e:
            print(f"Error during audit: {e}")
            return {"error": str(e)}

    def generate_search_queries(self) -> Dict[str, Any]:
        """
        Generates targeted search queries from audit gaps to guide human research.
        Uses the audit result and research plan to create structured search strategies.
        
        Returns:
            Dict containing search_strategies and batch_summary
        """
        print("\n--- Generating Search Queries ---")
        
        # Load audit result
        audit_path = os.path.join(self.storage_dir, "audit_result.json")
        if not os.path.exists(audit_path):
            print("No audit result found. Run audit mode first.")
            return {"error": "No audit result found. Run --mode audit first."}
        
        with open(audit_path, 'r') as f:
            audit_result = json.load(f)
        
        # Extract gaps from audit
        research_backlog = audit_result.get("research_backlog", [])
        question_coverage = audit_result.get("question_coverage", [])
        
        # Also collect blocking_gaps from question_coverage
        all_gaps = []
        for item in research_backlog:
            all_gaps.append({
                "source": "research_backlog",
                "priority": item.get("priority", 99),
                "blocks_question": item.get("blocks_question", ""),
                "missing_info": item.get("missing_info", ""),
                "initial_query": item.get("targeted_query", "")
            })
        
        for q in question_coverage:
            if q.get("answerable") in ["Partial", "No"]:
                for gap in q.get("blocking_gaps", []):
                    all_gaps.append({
                        "source": "question_coverage",
                        "priority": 2 if q.get("answerable") == "No" else 3,
                        "blocks_question": q.get("question", ""),
                        "missing_info": gap,
                        "initial_query": ""
                    })
        
        if not all_gaps:
            print("No gaps found in audit. Knowledge graph may be complete.")
            return {"search_strategies": [], "batch_summary": {"total_gaps": 0}}
        
        print(f"  Found {len(all_gaps)} gaps to address.")
        
        # Load research plan for context
        plan_path = os.path.join(self.storage_dir, "research_plan.json")
        research_questions = "Not available."
        domain_context = "General research domain."
        
        if os.path.exists(plan_path):
            with open(plan_path, 'r') as f:
                plan = json.load(f)
            
            questions = plan.get("refined_research_questions", [])
            if questions:
                research_questions = "\n".join([f"- {q}" for q in questions])
            
            # Build domain context from ontology
            ontology = plan.get("target_ontology", {})
            if ontology:
                themes = list(ontology.keys())
                domain_context = f"Research domain covers: {', '.join(themes)}."
        
        # Run the search query generation skill
        print("Generating search strategies...")
        try:
            result_str = self.skills.run_skill(
                "generate_search_queries",
                research_questions=research_questions,
                domain_context=domain_context,
                audit_gaps_json=json.dumps(all_gaps, indent=2)
            )
            
            # Parse JSON output
            if "```json" in result_str:
                result_str = result_str.split("```json")[1].split("```")[0].strip()
            elif "```" in result_str:
                result_str = result_str.split("```")[1].split("```")[0].strip()
            
            search_result = json.loads(result_str)
            
            # Print summary
            strategies = search_result.get("search_strategies", [])
            summary = search_result.get("batch_summary", {})
            
            print(f"\n  Generated {len(strategies)} search strategies.")
            print(f"  High priority: {summary.get('high_priority_count', 'N/A')}")
            print(f"  Suggested order: {summary.get('suggested_search_order', 'N/A')[:100]}...")
            
            return search_result
            
        except Exception as e:
            print(f"Error generating search queries: {e}")
            return {"error": str(e)}

    def benchmark_report(self, report_path: str, baseline_model: str = "gemini-2.5-flash") -> Dict[str, Any]:
        """
        Benchmark a research report for claim grounding and accuracy.
        
        Steps:
        1. Extract factual claims from the report
        2. Verify each claim against vector store (grounding check)
        3. Query Gemini CLI with search for baseline answers
        4. Compare claims for concordance
        
        Args:
            report_path: Path to the report to benchmark
            baseline_model: Gemini model to use for internet-grounded baseline
            
        Returns:
            Dict with grounding stats and baseline comparison
        """
        import subprocess
        
        print("\n--- Benchmark: Extracting Claims ---")
        
        # Read report
        with open(report_path, 'r', encoding='utf-8') as f:
            report_text = f.read()
        
        # Truncate for LLM (focus on Detailed Findings section)
        if "## Detailed Findings" in report_text:
            detailed_start = report_text.find("## Detailed Findings")
            detailed_end = report_text.find("## Conclusion")
            if detailed_end == -1:
                detailed_end = len(report_text)
            report_text = report_text[detailed_start:detailed_end][:12000]
        else:
            report_text = report_text[:12000]
        
        # 1. Extract claims
        try:
            claims_str = self.skills.run_skill(
                "extract_claims",
                report_text=report_text
            )
            
            if "```json" in claims_str:
                claims_str = claims_str.split("```json")[1].split("```")[0].strip()
            elif "```" in claims_str:
                claims_str = claims_str.split("```")[1].split("```")[0].strip()
            
            claims_data = json.loads(claims_str)
            our_claims = claims_data.get("claims", [])
            print(f"  Extracted {len(our_claims)} claims from report.")
            
        except Exception as e:
            print(f"Error extracting claims: {e}")
            return {"error": f"Claim extraction failed: {e}"}
        
        # 2. Verify claims against vector store
        print("\n--- Benchmark: Grounding Check ---")
        grounded_claims = []
        ungrounded_claims = []
        
        for claim in our_claims:
            claim_text = claim.get("claim_text", "")
            evidence = self.store.query(claim_text, n_results=3)
            
            # Check if any evidence has high similarity
            if evidence:
                best_score = max(ev.get("score", 0) for ev in evidence)
                if best_score > 0.5:  # Threshold for "grounded"
                    grounded_claims.append({
                        "claim": claim_text,
                        "score": best_score,
                        "evidence_preview": evidence[0].get("content", "")[:200]
                    })
                else:
                    ungrounded_claims.append(claim_text)
            else:
                ungrounded_claims.append(claim_text)
        
        grounding_rate = len(grounded_claims) / len(our_claims) if our_claims else 0
        print(f"  Grounded: {len(grounded_claims)}/{len(our_claims)} ({grounding_rate*100:.1f}%)")
        
        # 3. Get baseline from Gemini CLI with search
        print(f"\n--- Benchmark: Getting Baseline from {baseline_model} ---")
        
        # Load research questions for the baseline query
        plan_path = os.path.join(self.storage_dir, "research_plan.json")
        if os.path.exists(plan_path):
            with open(plan_path, 'r') as f:
                plan = json.load(f)
            questions = plan.get("refined_research_questions", [])[:3]  # Limit to save tokens
        else:
            questions = ["What are CCW cardiovascular algorithms?"]
        
        baseline_prompt = f"""Answer these research questions with specific details and citations:
{chr(10).join(f'- {q}' for q in questions)}

Focus on: specific numbers, thresholds, ICD codes, validation metrics."""
        
        try:
            # Call Gemini CLI with search
            result = subprocess.run(
                ["gemini", "-m", baseline_model, "--search", baseline_prompt],
                capture_output=True,
                text=True,
                timeout=120
            )
            baseline_response = result.stdout if result.returncode == 0 else ""
            
            if baseline_response:
                print(f"  Baseline response received ({len(baseline_response)} chars)")
                
                # Extract claims from baseline
                baseline_claims_str = self.skills.run_skill(
                    "extract_claims",
                    report_text=baseline_response[:8000]
                )
                
                if "```json" in baseline_claims_str:
                    baseline_claims_str = baseline_claims_str.split("```json")[1].split("```")[0].strip()
                
                baseline_claims_data = json.loads(baseline_claims_str)
                baseline_claims = baseline_claims_data.get("claims", [])
                print(f"  Extracted {len(baseline_claims)} baseline claims.")
            else:
                print("  Warning: No baseline response received")
                baseline_claims = []
                
        except subprocess.TimeoutExpired:
            print("  Baseline query timed out")
            baseline_claims = []
        except FileNotFoundError:
            print("  Warning: gemini CLI not found. Install with: pip install google-gemini-cli")
            baseline_claims = []
        except Exception as e:
            print(f"  Baseline error: {e}")
            baseline_claims = []
        
        # 4. Compare claims
        print("\n--- Benchmark: Computing Concordance ---")
        baseline_overlap = {"overlap_rate": 0, "unique_count": len(our_claims), "contradiction_count": 0}
        
        if baseline_claims:
            try:
                comparison_str = self.skills.run_skill(
                    "compare_claims",
                    our_claims=json.dumps([c.get("claim_text", "") for c in our_claims[:20]], indent=2),
                    baseline_claims=json.dumps([c.get("claim_text", "") for c in baseline_claims[:20]], indent=2)
                )
                
                if "```json" in comparison_str:
                    comparison_str = comparison_str.split("```json")[1].split("```")[0].strip()
                
                comparison_data = json.loads(comparison_str)
                baseline_overlap = comparison_data.get("summary", baseline_overlap)
                
            except Exception as e:
                print(f"  Comparison error: {e}")
        
        return {
            "total_claims": len(our_claims),
            "grounded_claims": len(grounded_claims),
            "ungrounded_claims": len(ungrounded_claims),
            "grounding_rate": grounding_rate,
            "grounded_details": grounded_claims[:10],  # Cap for readability
            "ungrounded_list": ungrounded_claims[:10],
            "baseline_claims_count": len(baseline_claims),
            "baseline_overlap": baseline_overlap
        }
