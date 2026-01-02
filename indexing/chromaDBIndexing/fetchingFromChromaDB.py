import os
from dotenv import load_dotenv
import chromadb


# -------------------------------
# Load project path from .env
# -------------------------------
load_dotenv()
PROJECT_PATH = os.getenv("PROJECT_PATH", "./project")
CHROMADB_PATH = os.getenv("CHROMADB_PATH", "./project")
CHROMADB_COLLECTION = os.getenv("CHROMADB_COLLECTION", "codebase")

# -------------------------------
# Connect to ChromaDB
# -------------------------------
chroma_client = chromadb.PersistentClient(path=CHROMADB_PATH)
collection = chroma_client.get_collection(name=CHROMADB_COLLECTION)

# -------------------------------------------
# Test query
# -------------------------------------------
query = [ "Discount books", "Apply 20% discount", "Book purchase", "Calculate total cost", "Determine final price"]

results = collection.query(
    query_texts=query,
    n_results=3
)

print("Node IDs:")

for i in range(2):
    print(f"This is the id: {results['ids'][0][i]}")
    print(f"This is the discription: {results['documents'][0][i]}\n\n")