import os
import sys
import logging
from functools import lru_cache
from dotenv import load_dotenv

from chromadb.config import Settings
from sentence_transformers import SentenceTransformer

# Load environment variables
load_dotenv()

# Get project path from environment and add to sys.path
project_path = os.getenv('PROJECT_PATH')
sys.path.insert(0, project_path)

from components.neo4jmanager import Neo4jConnectionManager
from components.chroma_client_helper import ChromaClientSingleton
from indexing.chromaDBIndexing.descriptionMaker import generate_node_description


class ChromaIndexer:
    """
    Indexes Neo4j graph nodes into ChromaDB using embeddings.
    Uses:
      - Neo4jConnectionManager (singleton)
      - ChromaClientSingleton (singleton)
    """

    def __init__(self):
        load_dotenv()

        # -----------------------
        # Logging
        # -----------------------
        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s | %(levelname)s | %(message)s",
            handlers=[logging.StreamHandler()]
        )
        self.logger = logging.getLogger(__name__)

        # -----------------------
        # Load environment vars
        # -----------------------
        self.collection_name = os.getenv("CHROMADB_COLLECTION", "codebase")
        self.db_path = os.getenv("CHROMADB_PATH", "./chroma_db")

        # -----------------------
        # Initialize singletons
        # -----------------------
        self.neo4j = self._initialize_neo4j()
        self.chroma_client, self.collection = self._initialize_chroma()
        self.embedder = self._load_embedding_model()

    # ======================================================================
    # INITIALIZATION
    # ======================================================================

    def _initialize_neo4j(self):
        """Initialize Neo4j from singleton."""
        try:
            neo4j = Neo4jConnectionManager.get_instance()
            self.logger.info("✅ Connected to Neo4j (singleton)")
            return neo4j
        except Exception as e:
            self.logger.error(f"❌ Failed to initialize Neo4j: {e}")
            raise

    def _initialize_chroma(self):
        """Initialize Chroma DB from new singleton."""
        try:
            singleton = ChromaClientSingleton.get_instance(
                path=self.db_path,
                collection_name=self.collection_name,
                allow_reset=True  # Reset only when indexing
            )

            self.logger.info(f"✅ Connected to ChromaDB collection (singleton): {self.collection_name}")
            self.logger.info("🧹 Resetting ChromaDB collection...")
            singleton.client.reset()
            return singleton.get_client_and_collection()

        except Exception as e:
            self.logger.error(f"❌ Failed to initialize ChromaDB: {e}")
            raise

    @staticmethod
    @lru_cache(maxsize=1)
    def _load_embedding_model():
        """Load embedding model once."""
        model_name = "all-MiniLM-L6-v2"
        logging.info(f"🧠 Loading embedding model: {model_name}")
        return SentenceTransformer(model_name)

    # ======================================================================
    # DATA FETCH + PROCESSING
    # ======================================================================

    def _fetch_all_nodes(self):
        """Fetch all nodes from Neo4j."""
        query = "MATCH (n) RETURN properties(n) AS n"

        with self.neo4j.get_session_context() as session:
            result = session.run(query)
            nodes = [record["n"] for record in result]

        self.logger.info(f"📦 Total nodes fetched from Neo4j: {len(nodes)}")
        return nodes

    def _generate_descriptions(self, nodes):
        """Generate short semantic summaries for nodes."""
        descriptions = []

        for node in nodes:
            try:
                if "body" not in node:
                    descriptions.append("")
                    continue

                desc = generate_node_description(node)
                self.logger.info(f"🧩 Node {node.get('id')} → {desc[:80]}...")
                descriptions.append(desc)

            except Exception as e:
                self.logger.warning(f"⚠️ Failed description for {node.get('id')}: {e}")
                descriptions.append("")

        return descriptions

    def _encode_documents(self, documents):
        """Create embeddings for documents."""
        return self.embedder.encode(documents, show_progress_bar=True)

    # ======================================================================
    # WRITE TO CHROMA
    # ======================================================================

    def _add_to_chroma(self, ids, documents, metadatas, vectors):
        """Add vector embeddings to ChromaDB."""
        try:
            self.logger.info(f"🧠 Adding {len(ids)} items to ChromaDB...")
            self.collection.add(
                ids=ids,
                documents=documents,
                metadatas=metadatas,
                embeddings=vectors
            )
            self.logger.info("✅ Successfully added to ChromaDB")

        except Exception as e:
            self.logger.error(f"❌ Failed to add items to ChromaDB: {e}")
            raise

    # ======================================================================
    # MAIN PIPELINE
    # ======================================================================

    def run(self):
        """Main indexing pipeline."""
        try:
            nodes = self._fetch_all_nodes()

            ids = [n.get("id") for n in nodes if "id" in n]
            self.logger.info(f"🔑 IDs: {len(ids)} | Unique: {len(set(ids))}")

            documents = self._generate_descriptions(nodes)
            vectors = self._encode_documents(documents)

            metadatas = [
                {k: v for k, v in n.items() if k != "id"}
                for n in nodes
            ]

            self.logger.info(
                f"📊 Data — IDs: {len(ids)}, Docs: {len(documents)}, Vecs: {len(vectors)}, Meta: {len(metadatas)}"
            )

            self._add_to_chroma(ids, documents, metadatas, vectors)

        except Exception as e:
            self.logger.exception(f"❌ Indexing pipeline failed: {e}")


def chromadb_indexing():
    ChromaIndexer().run()

if __name__ == "__main__":
    ChromaIndexer().run()
    print("Running ChromaDB Indexing...")
