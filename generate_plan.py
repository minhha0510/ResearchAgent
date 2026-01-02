import os
from research_agent.agent import ResearchAgent
from research_agent.llm_client import GeminiCLIAdapter
from research_agent.utils import read_pdf

def main():
    llm = GeminiCLIAdapter()
    agent = ResearchAgent(llm_client=llm, skill_dir="ResearchAgent/SKILL", storage_dir="data")

    topic = "CCW Algorithms for Cardiovascular and Neurodegenerative Conditions"
    
    # Read the context/questions from the file
    with open("Research_questions_for_CMS.txt", "r") as f:
        raw_text = f.read()
    
    # Parse questions
    print("Parsing questions...")
    questions = agent.parse_input_to_questions(raw_text)
    
    # Generate Plan
    print("Generating Plan...")
    plan = agent.plan_research(topic, questions, context="Use the provided text as context.")
    
    if plan:
        print(f"Plan generated and saved to {os.path.join('data', 'research_plan.json')}")
        # Initialize graph with ontology
        if "target_ontology" in plan:
             agent.graph.update({"themes": plan["target_ontology"]})
             with open(os.path.join("data", "knowledge_graph.yaml"), "w") as f:
                f.write(agent.graph.to_yaml())

if __name__ == "__main__":
    main()
