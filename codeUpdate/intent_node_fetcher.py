# intent_node_fetcher.py
import os
import logging
from typing import List, Dict, Optional
import sys
from dotenv import load_dotenv
from openai import OpenAI

# Load environment variables
load_dotenv()

# Get project path from environment and add to sys.path
project_path = os.getenv('PROJECT_PATH')
sys.path.insert(0, project_path)

from components.chroma_client_helper import ChromaClientSingleton
from components.neo4jmanager import Neo4jConnectionManager
# If your project has Neo4j manager, we just import the manager type and will call get_session_context.
# from updatedIndexing.nodesandRelations.neo4j_manager import Neo4jConnectionManager


logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)
logger.addHandler(logging.StreamHandler())

DEFAULT_CHROMA_PATH = os.getenv("CHROMADB_PATH", "./project")
DEFAULT_CHROMA_COLLECTION = os.getenv("CHROMADB_COLLECTION", "codebase")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

class IntentNodeFetcher:
    """
    Class responsible for:
      - extracting developer intent from a ticket description (OpenAI)
      - converting intent to 3-5 search queries (OpenAI)
      - querying ChromaDB for matching nodes and returning top results
    """

    def __init__(self,
                 openai_client: Optional[OpenAI] = None,
                 chroma_path: str = DEFAULT_CHROMA_PATH,
                 chroma_collection: str = DEFAULT_CHROMA_COLLECTION):
        # initialize OpenAI client
        if openai_client is not None:
            self.client = openai_client
        else:
            if not OPENAI_API_KEY:
                logger.warning("OPENAI_API_KEY not set in environment - calls will fail until it's provided.")
            self.client = OpenAI(api_key=OPENAI_API_KEY)

        # initialize Chroma client (singleton)
        self.chroma = ChromaClientSingleton.get_instance(path=chroma_path, collection_name=chroma_collection)
        self.client_chroma, self.collection = self.chroma.get_client_and_collection()
        self.neo4j = Neo4jConnectionManager.get_instance()

    # ---------------------------
    # Intent-related prompts
    # ---------------------------
    @staticmethod
    def _intent_prompt_template(ticket_text: str) -> str:
        return (
            "You are an expert software engineer analyzing a request for modifying a C# codebase.\n\n"
            "Your job is to extract ONLY the core developer intent behind the request.\n\n"
            "### RULES\n"
            "- Rewrite the request into ONE clear, actionable development task.\n"
            "- Focus ONLY on code behavior that must change.\n"
            "- Do NOT mention Jira, tickets, project terms, or reasoning.\n"
            "- Use direct developer language: 'Update X to do Y', 'Modify the logic in method Z'.\n"
            "- Keep the result 2–4 sentences.\n"
            "- No bullet points.\n\n"
            "### OUTPUT FORMAT\n"
            "INTENT:\n"
            "<clean rewritten developer intent here>\n\n"
            "### ORIGINAL REQUEST\n"
            f"{ticket_text}"
        )

    @staticmethod
    def _search_query_prompt_template(intent_text: str) -> str:
        return (
            "You are assisting a static analysis engine that searches a C# codebase stored in a vector database.\n\n"
            "Using the intent below, generate highly targeted search queries that will retrieve relevant code nodes.\n\n"
            "### RULES\n"
            "- Produce 3–5 short search queries.\n"
            "- Each query must focus on the exact behavior or code area likely to be modified.\n"
            "- Refer to likely method names, class responsibilities, or common naming patterns.\n"
            "- No long sentences. No explanations. Just search phrases.\n\n"
            "### OUTPUT FORMAT\n"
            "SEARCH_QUERIES:\n"
            "- query 1\n"
            "- query 2\n"
            "- query 3\n"
            "- query 4\n"
            "- query 5\n\n"
            "### INTENT\n"
            f"{intent_text}"
        )

    # ---------------------------
    # Public methods
    # ---------------------------
    def extract_intent(self, ticket_text: str) -> str:
        """Call OpenAI to distill ticket_text into developer intent"""
        prompt = self._intent_prompt_template(ticket_text)
        try:
            logger.info("Requesting intent distillation from OpenAI...")
            resp = self.client.responses.create(
                model="gpt-4o-mini",
                input=prompt
            )
            intent = resp.output_text
            logger.info("Extracted intent: %s", intent if intent else "<empty>")
            return intent
        except Exception as exc:
            logger.exception("Failed to extract intent: %s", exc)
            raise

    def generate_search_queries(self, intent_text: str) -> List[str]:
        """Use OpenAI to create 3-5 short search queries from the intent"""
        prompt = self._search_query_prompt_template(intent_text)
        try:
            logger.info("Requesting search queries from OpenAI...")
            resp = self.client.responses.create(
                model="gpt-4o-mini",
                input=prompt
            )
            block = resp.output_text or ""
            # parse lines starting with "- "
            queries = [line.replace("- ", "").strip() for line in block.splitlines() if line.strip().startswith("- ")]
            if not queries:
                logger.warning("No queries parsed from model response. Falling back to simple queries.")
                # simple fallback
                return [intent_text.split()[0], "discount method", "book pricing logic"]
            logger.info(f"Generated {len(queries)}%d queries")
            print(queries)
            return queries
        except Exception as exc:
            logger.exception("Failed to generate search queries: %s", exc)
            raise

    def query_chroma(self, queries: List[str], n_results: int = 3) -> Dict:
        """
        Query ChromaDB using the provided queries list. Returns raw results dict
        """
        if not queries:
            raise ValueError("Empty queries list passed to query_chroma()")
        try:
            logger.info("Querying ChromaDB with %d queries...", len(queries))
            results = self.collection.query(query_texts=queries, n_results=n_results)
            logger.debug("ChromaDB query returned keys: %s", list(results.keys()))
            return results
        except Exception as exc:
            logger.exception("ChromaDB query failed: %s", exc)
            raise

    def resolveFilePath(self, node_id: str) -> Optional[str]:
        query = "MATCH (n {id: $id}) RETURN n"
        with self.neo4j.get_session() as session:
            result = session.run(query, id=node_id)
            record = result.single()
            if record:
                return record["n"]
        return None

    def get_top_node(self, chroma_results: Dict) -> Optional[Dict]:
        """
        Parse chroma results and return the top node metadata/doc.
        Assumes chroma returns 'ids' and 'documents' as list-of-lists.
        """
        try:
            ids = chroma_results.get("ids", [[]])
            docs = chroma_results.get("documents", [[]])
            if ids and ids[0]:
                node_id = ids[0][0]
                document = docs[0][0] if docs and docs[0] else ""
                logger.info("Top node id: %s", node_id)
                return {"id": node_id, "document": document, "node_data": self.resolveFilePath(node_id)}
            logger.info("No nodes returned from ChromaDB")
            return None
        except Exception as exc:
            logger.exception("Failed to parse chroma results: %s", exc)
            raise

# ---------------------------
# Example usage (CLI-friendly)
# ---------------------------
if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Extract intent and find top Chroma node.")
    parser.add_argument("--ticket", "-t", required=True, help="Jira/ticket description text")
    parser.add_argument("--chroma-path", default=DEFAULT_CHROMA_PATH)
    parser.add_argument("--chroma-collection", default=DEFAULT_CHROMA_COLLECTION)
    args = parser.parse_args()

    # ensure singleton is initialized with provided path/collection
    ChromaClientSingleton.get_instance(path=args.chroma_path, collection_name=args.chroma_collection)

    fetcher = IntentNodeFetcher()
    intent = fetcher.extract_intent(args.ticket)
    queries = fetcher.generate_search_queries(intent)
    chroma_res = fetcher.query_chroma(queries, n_results=1)
    top = fetcher.get_top_node(chroma_res)
    print("TOP:", top)
