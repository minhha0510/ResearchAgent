import os
import requests
import subprocess
import json
import tempfile
from abc import ABC, abstractmethod

class LLMClient(ABC):
    @abstractmethod
    def generate(self, prompt: str, system_prompt: str = None) -> str:
        """Generates text from the LLM."""
        pass

class DeepSeekClient(LLMClient):
    def __init__(self, api_key: str = None, model: str = "deepseek-chat"):
        self.api_key = api_key or os.getenv("DEEP_SEEK_API_KEY")
        if not self.api_key:
            raise ValueError("DeepSeek API Key not found. Please set DEEP_SEEK_API_KEY in .env or pass it explicitly.")
        self.model = model
        self.api_url = "https://api.deepseek.com/v1/chat/completions" # Verify URL if needed, usually generic OpenAI compatible

    def generate(self, prompt: str, system_prompt: str = None) -> str:
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}"
        }
        
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        data = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.0  # Zero for deterministic extraction
        }

        try:
            response = requests.post("https://api.deepseek.com/chat/completions", headers=headers, json=data)
            response.raise_for_status()
            result = response.json()
            return result['choices'][0]['message']['content']
        except Exception as e:
            # Fallback debug or error handling
            print(f"Error communicating with DeepSeek: {e}")
            if 'response' in locals():
                print(f"Response: {response.text}")
            return ""

class GeminiCLIAdapter(LLMClient):
    def __init__(self, model_flag: str = None):
        # Allow passing specific model flags if needed
        self.model_flag = model_flag 

    def generate(self, prompt: str, system_prompt: str = None) -> str:
        # Construct the input. System prompt might need to be prepended if CLI doesn't support it directly as a flag
        # Combine without "System:"/"User:" labels to avoid confusing the CLI
        full_prompt = prompt
        if system_prompt:
            full_prompt = f"{system_prompt}\n\nTask: {prompt}\n\nIMPORTANT: Output ONLY the result (e.g. JSON). Do not converse. Do not say 'OK'."
        
        try:
            # Using stdin for robust prompt passing
            # This avoids command line limits and ensures text is treated as input stream
            cmd = ["cmd", "/c", "gemini.cmd"] 
            
            process = subprocess.run(
                cmd, 
                input=full_prompt,
                capture_output=True, 
                text=True, 
                encoding='utf-8'
            )
            
            if process.returncode != 0:
                print(f"Gemini CLI Error: {process.stderr}")
                return ""
            
            output = process.stdout.strip()
            # print(f"DEBUG: Gemini Raw Output: {output[:500]}...") # Debugging removed for prod
            return output

        except Exception as e:
            print(f"Error calling Gemini CLI: {e}")
            return ""
