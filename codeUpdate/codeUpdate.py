import os
import difflib
from typing import List, Dict, Optional
from openai import OpenAI


class CodeUpdateEngine:
    """
    Handles file updates using intent + GPT.
    Designed to integrate with Streamlit without printing or blocking.
    """

    def __init__(self, openai_client: Optional[OpenAI] = None):
        self.client = openai_client or OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

    # ----------------------------------------------------------------------
    # File utilities
    # ----------------------------------------------------------------------
    @staticmethod
    def read_file(path: str) -> str:
        if not os.path.exists(path):
            raise FileNotFoundError(f"File not found: {path}")
        with open(path, "r", encoding="utf-8") as f:
            return f.read()

    @staticmethod
    def write_file(path: str, content: str):
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)

    # ----------------------------------------------------------------------
    # Diff generator
    # ----------------------------------------------------------------------
    @staticmethod
    def generate_diff(original: str, updated: str, filename: str) -> str:
        diff = difflib.unified_diff(
            original.splitlines(),
            updated.splitlines(),
            fromfile=f"{filename} (original)",
            tofile=f"{filename} (updated)",
            lineterm=""
        )
        return "\n".join(diff)

    # ----------------------------------------------------------------------
    # GPT update function
    # ----------------------------------------------------------------------
    def gpt_update_file(self, file_content: str, intent: str, file_path: str, context: Optional[str] = None) -> str:
        prompt = f"""
        You are a C# expert.

        Intent: {intent}

        File: {file_path}
        Current code:
        {file_content}

        Task:
        - Update the logic to fulfill the intent.
        - Do NOT rename methods or variables.
        - Keep all other functionality intact.
        - Annotate changes with '// MODIFIED'.
        - If context is provided, consider impacts: {context}

        Output ONLY the full modified code.
        """

        try:
            resp = self.client.responses.create(
                model="gpt-4o-mini",
                input=prompt
            )
            return resp.output_text
        except Exception as e:
            raise RuntimeError(f"GPT update failed: {e}")

    # ----------------------------------------------------------------------
    # High-level update pipeline (NON-BLOCKING)
    # ----------------------------------------------------------------------
    def process_root_file(self, root_file_path: str, intent: str) -> Dict:
        """
        Reads file → gets GPT update → returns updated code + diff.
        Streamlit handles approvals separately.
        """
        original = self.read_file(root_file_path)
        updated = self.gpt_update_file(original, intent, root_file_path)

        diff = self.generate_diff(original, updated, root_file_path)

        return {
            "file_path": root_file_path,
            "original": original,
            "updated": updated,
            "diff": diff
        }

    def process_adjacent_file(self, adj_file_path: str, intent: str, root_file: str) -> Dict:
        """
        Same as above but includes context that root was modified.
        """
        original = self.read_file(adj_file_path)
        updated = self.gpt_update_file(
            original,
            intent,
            adj_file_path,
            context=f"Root file {root_file} was modified."
        )

        diff = self.generate_diff(original, updated, adj_file_path)

        return {
            "file_path": adj_file_path,
            "original": original,
            "updated": updated,
            "diff": diff
        }

    # ----------------------------------------------------------------------
    # Save approved code
    # ----------------------------------------------------------------------
    def apply_update(self, file_path: str, updated_code: str):
        """Actually write new code to disk."""
        self.write_file(file_path, updated_code)
        return True
