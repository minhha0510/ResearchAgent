import yaml
import os
from typing import Dict, Any, List
from .llm_client import LLMClient

class SkillManager:
    def __init__(self, llm: LLMClient, skill_dir: str):
        self.llm = llm
        self.skills = self._load_skills(skill_dir)

    def _load_skills(self, skill_dir: str) -> Dict[str, Any]:
        skills = {}
        if not os.path.exists(skill_dir):
            print(f"Warning: Skill directory {skill_dir} not found.")
            return skills
            
        for root, _, files in os.walk(skill_dir):
            for file in files:
                if file.endswith('.yaml') or file.endswith('.yml'):
                    path = os.path.join(root, file)
                    try:
                        with open(path, 'r') as f:
                            data = yaml.safe_load(f)
                            if data and 'skills' in data:
                                skills.update(data['skills'])
                    except Exception as e:
                        print(f"Error loading skill {file}: {e}")
        return skills

    def run_skill(self, skill_name: str, **kwargs) -> str:
        if skill_name not in self.skills:
            raise ValueError(f"Skill '{skill_name}' not found. Available: {list(self.skills.keys())}")
        
        skill_def = self.skills[skill_name]
        prompt_template = skill_def.get('prompt', '')
        
        try:
            prompt = prompt_template.format(**kwargs)
        except KeyError as e:
            raise ValueError(f"Missing argument for skill '{skill_name}': {e}")
            
        return self.llm.generate(prompt)
