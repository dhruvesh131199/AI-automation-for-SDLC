"""
Quick test script to verify Ollama connection.

Run this to ensure your LLM setup is working correctly.
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from dotenv import load_dotenv
from llm_wrapper import LLMClient

load_dotenv()


def test_ollama():
    """Test Ollama connection and model."""
    print("=" * 60)
    print("  DevAug 360 - Ollama Connection Test")
    print("=" * 60)
    
    # Check environment
    ollama_url = os.getenv('OLLAMA_HOST_URL')
    ollama_model = os.getenv('OLLAMA_MODEL')
    
    print(f"\nConfiguration:")
    print(f"  URL: {ollama_url}")
    print(f"  Model: {ollama_model}")
    
    if not ollama_url or not ollama_model:
        print("\n❌ ERROR: OLLAMA_HOST_URL or OLLAMA_MODEL not set in .env")
        return False
    
    # Initialize client
    print("\n[1/3] Initializing LLM client...")
    try:
        client = LLMClient()
        print("✅ Client initialized")
    except Exception as e:
        print(f"❌ Failed to initialize: {e}")
        return False
    
    # Test task generation
    print("\n[2/3] Testing task generation...")
    try:
        tasks = client.generate_tasks("Create a simple calculator class")
        print(f"✅ Generated {len(tasks)} tasks:")
        for i, task in enumerate(tasks, 1):
            print(f"   {i}. {task}")
    except Exception as e:
        print(f"❌ Task generation failed: {e}")
        return False
    
    # Test code generation
    print("\n[3/3] Testing code generation...")
    try:
        code = client.generate_code(
            "Create a C# method that adds two numbers",
            context_docs=[]
        )
        print(f"✅ Generated code ({len(code)} characters)")
        print("\nSample output:")
        print("-" * 40)
        print(code[:200] + "..." if len(code) > 200 else code)
        print("-" * 40)
    except Exception as e:
        print(f"❌ Code generation failed: {e}")
        return False
    
    print("\n" + "=" * 60)
    print("  ✅ All tests passed! Ollama is ready.")
    print("=" * 60)
    return True


if __name__ == '__main__':
    success = test_ollama()
    sys.exit(0 if success else 1)
