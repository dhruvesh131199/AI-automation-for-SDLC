# kickstart/llm_wrapper.py

import os
import requests 
from typing import List, Dict
from dotenv import load_dotenv, dotenv_values

class LLMClient:
    """
    The Brain of the agent. Handles communication with the local Ollama LLM 
    for all reasoning and generation tasks (Intent, Code, Tests).
    """
    def __init__(self, host_url: str | None = None, model: str | None = None):
        # Ensure .env variables are available even if the importer didn't load them yet
        # Force override=True to pick up any .env changes
        try:
            load_dotenv(override=True)
        except Exception:
            pass

        # Also read directly from .env file to avoid stale process env values
        file_vals = {}
        try:
            file_vals = dotenv_values('.env') or {}
        except Exception:
            file_vals = {}

        # Allow explicit overrides from the caller (Streamlit UI) first,
        # then .env file values, then existing environment as last resort
        env_host = os.getenv('OLLAMA_HOST_URL')
        env_model = os.getenv('OLLAMA_MODEL')
        file_host = file_vals.get('OLLAMA_HOST_URL')
        file_model = file_vals.get('OLLAMA_MODEL')
        host_url = host_url or file_host or env_host
        model = model or file_model or env_model

        # Validation checks to ensure tokens and services are configured
        if not host_url or not model:
            raise ValueError("OLLAMA_HOST_URL and OLLAMA_MODEL must be set (via .env or UI overrides).")
            
        self.api_url = f"{host_url.rstrip('/')}/api/generate"
        self.model = model
        print(f"[LLM] Client initialized: {self.model} at {self.api_url}")

    def _call_ollama(self, prompt: str) -> str:
        """Internal function to handle the API call to the Ollama service."""
        try:
            # The payload for the Ollama generate endpoint
            payload = {
                "model": self.model,
                "prompt": prompt,
                "stream": False,  # Request the full response at once
                "options": {
                    "temperature": 0.2, # Low temperature for reliable, deterministic code
                }
            }
            
            # Send the request to the Ollama API
            # Use a generous timeout for a large local model 
            response = requests.post(self.api_url, json=payload, timeout=120) 
            response.raise_for_status() # Raise an exception for HTTP errors (4xx or 5xx)
            
            data = response.json()
            return data.get("response", "").strip()

        except requests.exceptions.RequestException as e:
            # This handles connection errors, which are common with Docker networking
            # Log the exception and return a more descriptive error string so the UI can show
            # helpful diagnostics without raising across the codebase.
            print(f"[LLM ERROR] Could not connect to Ollama: {e}")
            return f"ERROR: Could not connect to LLM service: {e}"
        except ValueError as e:
            # JSON decode errors or unexpected response shape
            print(f"[LLM ERROR] Invalid JSON response from Ollama: {e}")
            return f"ERROR: Invalid response from LLM service: {e}"
        except Exception as e:
            # Catch-all for any other unexpected issues contacting/parsing the LLM response
            print(f"[LLM ERROR] Unexpected error when calling Ollama: {e}")
            return f"ERROR: LLM call failed: {e}"

    def generate_tasks(self, prompt: str) -> List[str]:
        """
        Role: Intent Distillation (Step 1 of Orchestration). 
        Breaks a raw ticket into a list of concise technical action items for HITL review.
        """
        system_prompt = (
            "You are an expert AI software planner. Your job is to take a raw user request "
            "and break it down into a numbered list of 3-5 concise, technical action items. "
            "Respond ONLY with the numbered list. Do not add any conversational text."
        )
        
        user_prompt = f"{system_prompt}\n\nRaw Request:\n{prompt}"
        
        llm_response = self._call_ollama(user_prompt)
        
        if llm_response.startswith("ERROR"):
            return [llm_response]

        # Basic post-processing to parse the numbered list 
        tasks = []
        for line in llm_response.split('\n'):
            # Simple check for numbered lists (1. task, 2. task)
            if line.strip().startswith(('1.', '2.', '3.', '4.', '5.')):
                 tasks.append(line.split('.', 1)[-1].strip())
            
        return tasks if tasks else [prompt] # Fallback to original prompt if parsing fails

    def generate_code(self, instruction: str, context_docs: List[str] = None) -> str:
        """
        Role: Core Code Generation. 
        Generates production code and tests, grounded by RAG context.
        """
        context_docs = context_docs if context_docs else []
        context_str = "\n\n--- EXISTING CODE CONTEXT ---\n" + "\n\n".join(context_docs)
        
        system_prompt = (
            "You are an AI software developer specializing in C#. Fulfill the instruction based "
            "on the provided context from the existing codebase. Respond ONLY with the raw code "
            "and unit tests required. Do not add any explanations, conversational text, or markdown code blocks."
        )
        
        full_prompt = (
            f"{system_prompt}\n\n"
            f"{context_str}\n\n"
            f"--- TECHNICAL INSTRUCTION ---\n{instruction}"
        )
        
        llm_response = self._call_ollama(full_prompt)
        
        if llm_response.startswith("ERROR"):
            return llm_response
            
        return llm_response # Returns the raw code/test block