import os
from dotenv import load_dotenv
import chromadb
from neo4j import GraphDatabase
from openai import OpenAI
import logging

# ----------------------------------
# Load environment variables
# ----------------------------------
load_dotenv()
CHROMADB_PATH = os.getenv("CHROMADB_PATH", "./project")
CHROMADB_COLLECTION = os.getenv("CHROMADB_COLLECTION", "codebase")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

client = OpenAI(api_key=OPENAI_API_KEY)

# ----------------------------------
# Connect to ChromaDB
# ----------------------------------
chroma_client = chromadb.PersistentClient(path=CHROMADB_PATH)
collection = chroma_client.get_collection(name=CHROMADB_COLLECTION)

# -------------------------------
# Input Ticket Description
# -------------------------------
description = "Change the logic of the discount method, It should add 20% discount on all the books"


# -------------------------------
# 1. Extract INTENT from ticket
# -------------------------------
prompt_extract_intent = f"""
You are an expert software engineer analyzing a request for modifying a C# codebase.

Your job is to extract ONLY the core **developer intent** behind the request.

### RULES
- Rewrite the request into ONE clear, actionable development task.
- Focus ONLY on code behavior that must change.
- Do NOT mention Jira, tickets, project terms, or reasoning.
- Use direct developer language: “Update X to do Y”, “Modify the logic in method Z”.
- Keep the result 2–4 sentences.
- No bullet points.

### OUTPUT FORMAT
INTENT:
<clean rewritten developer intent here>

### ORIGINAL REQUEST
{description}
"""

print("\nGenerating INTENT...\n")

response = client.responses.create(
    model="gpt-4o-mini",
    input=prompt_extract_intent
)

intent_text = response.output_text
print("INTENT:\n", intent_text, "\n\n")


# -------------------------------
# 2. Generate Search Queries
# -------------------------------
prompt_generate_search_queries = f"""
You are assisting a static analysis engine that searches a C# codebase stored in a vector database.

Using the intent below, generate highly targeted search queries that will retrieve relevant code nodes.

### RULES
- Produce **3–5 short search queries**.
- Each query must focus on the exact behavior or code area likely to be modified.
- Refer to likely method names, class responsibilities, or common naming patterns.
- No long sentences. No explanations. Just search phrases.
- Assume you do NOT know the exact codebase.

### OUTPUT FORMAT
SEARCH_QUERIES:
- query 1
- query 2
- query 3
- query 4
- query 5

### INTENT
{intent_text}
"""

print("Generating Search Queries...\n")

response = client.responses.create(
    model="gpt-4o-mini",
    input=prompt_generate_search_queries
)

search_query_block = response.output_text
print("Search Query Output:\n", search_query_block, "\n\n")

# -------------------------------
# Extract raw queries into list
# -------------------------------
queries = []
for line in search_query_block.splitlines():
    if line.strip().startswith("- "):
        queries.append(line.replace("- ", "").strip())

# Use only the queries (fallback to empty if extraction fails)
#queries = queries or ["discount method", "book pricing logic", "apply discount"]

print("Parsed Queries:", queries, "\n")


# -------------------------------
# 3. Query ChromaDB
# -------------------------------
results = collection.query(
    query_texts=queries,
    n_results=1
)

print("Top Matching Nodes from ChromaDB:\n")
print(f"- Node ID: {results['ids'][0][0]}")
print(f"  Description: {results['documents'][0][0]}\n")




# Next steps:
# - load connections from Neo4j
uri = os.getenv('NEO4J_URI', 'bolt://localhost:7687')
user = os.getenv('NEO4J_USER', 'neo4j')
password = os.getenv('NEO4J_PASSWORD')
driver = GraphDatabase.driver(uri, auth=(user, password))

node_id = results['ids'][0][0]

"""
Fetches all nodes directly connected (incoming/outgoing ANY relationship).
"""

query = """
MATCH (n {id: $node_id})-[r]-(adj)
RETURN DISTINCT r, adj
"""

with driver.session() as session:
    results = session.run(query, {"node_id": node_id})

    adjacent = []
    for record in results:
        relationship = record["r"]
        adj_node = record["adj"]

        adjacent.append({
            "relationship_type": relationship.type,
            "relationship_props": dict(relationship),
            "node": dict(adj_node)
        })

print("Adjacent Nodes and Relationships:\n")
for n in adjacent:
    print(n['type'])
    print('------------------------------------')

driver.close()

# - generate code patch with GPT
