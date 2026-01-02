from research_agent.llm_client import DeepSeekClient
from dotenv import load_dotenv
import os

load_dotenv()

def test_deepseek():
    print("Testing DeepSeek Client...")
    api_key = os.getenv("DEEP_SEEK_API_KEY")
    print(f"API Key present: {bool(api_key)}")
    
    client = DeepSeekClient()
    try:
        response = client.generate("Say hello", system_prompt="You are a helpful assistant")
        print(f"Response: {response}")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    test_deepseek()
