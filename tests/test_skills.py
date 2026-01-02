from research_agent.skills import SkillManager
from research_agent.llm_client import DeepSeekClient
import os

class MockLLM(DeepSeekClient):
    def generate(self, prompt, system_prompt=None):
        return "Mock Response"

def test_skills():
    print("Testing Skill Loading...")
    # Mock LLM to avoid API calls just for loading test
    llm = MockLLM(api_key="fake")
    
    manager = SkillManager(llm, "SKILL")
    print(f"Loaded skills: {list(manager.skills.keys())}")
    
    if "synthesis_rag" in manager.skills:
        print("SUCCESS: synthesis_rag loaded.")
        # Test formatting
        try:
            prompt = manager.run_skill(
                "synthesis_rag", 
                target_theme="Test", 
                concept_list="[A, B]", 
                evidence_list="Some evidence"
            )
            print("SUCCESS: synthesis_rag prompt formatted.")
            print(f"Prompt preview: {prompt[:50]}...")
        except Exception as e:
            print(f"ERROR formatting synthesis_rag: {e}")
    else:
        print("FAILURE: synthesis_rag NOT loaded.")

if __name__ == "__main__":
    test_skills()
