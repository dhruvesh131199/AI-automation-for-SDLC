import logging
from openai import OpenAI

from dotenv import load_dotenv
import os

load_dotenv()
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
if not OPENAI_API_KEY:
    raise ValueError("❌ OPENAI_API_KEY not found in environment. Please set it in .env")

class NodeDescriptionGenerator:
    def __init__(self, model_name: str = "gpt-4o-mini"):
        self.model_name = model_name
        self.client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s | %(levelname)s | %(message)s",
            handlers=[logging.StreamHandler()]
        )
        self.logger = logging.getLogger(__name__)

    def _build_prompt(self, node: dict) -> str:
        """Build a structured, small-LLM-friendly prompt for node description."""
        
        prompt = (
            "Your task is to generate a concise 2–3 sentence NATURAL LANGUAGE description "
            "of a C# code element. The description must explain the PURPOSE of the element, "
            "NOT rewrite the code.\n\n"
            "### Output Rules:\n"
            "- Mention whether it is a file, class, or method.\n"
            "- Explain the main responsibility or behavior.\n"
            "- Keep it short (2–3 sentences max).\n"
            "- Do NOT rewrite any code.\n"
            "- Do NOT explain your reasoning.\n\n"
        )

        # CLASS NODE
        if 'type' in node and node['type'].startswith('class'):
            class_name = node.get("name")
            prompt += (
                f"### Code Element: CLASS\n"
                f"Name: {class_name}\n\n"
                f"### Class Body (do NOT rewrite):\n"
                f"{node.get('body', '')}\n\n"
            )

        # METHOD NODE
        elif 'type' in node and node['type'].startswith('method'):
            method_name = node.get("name")
            class_name = node.get("methodWithClass", "").split(".")[0]
            prompt += (
                f"### Code Element: METHOD\n"
                f"Method Name: {method_name}\n"
                f"Containing Class: {class_name}\n\n"
                f"### Method Body (do NOT rewrite):\n"
                f"{node.get('body', '')}\n\n"
            )

        # FILE NODE
        elif 'type' in node and node['type'] == 'File':
            file_name = node.get("file", "").split("/")[-1]
            prompt += (
                f"### Code Element: FILE\n"
                f"File Name: {file_name}\n\n"
                f"### File Content (do NOT rewrite):\n"
                f"{node.get('body', '')}\n\n"
            )

        prompt += "### Final Task: Provide a 2–3 sentence description of this code element.\n"

        return prompt

    def generate_description(self, node: dict) -> str:
        """Generate a short description for a given node using OpenAI GPT-4o-mini"""
        try:
            prompt = self._build_prompt(node)
            response = self.client.responses.create(
                model=self.model_name,
                input=prompt
            )
            return response.output_text
        except Exception as e:
            self.logger.error(f"❌ Failed to generate description for node {node.get('id')}: {e}")
            return ""

# Exported function for compatibility with existing imports
def generate_node_description(node: dict) -> str:
    generator = NodeDescriptionGenerator()
    return generator.generate_description(node)
