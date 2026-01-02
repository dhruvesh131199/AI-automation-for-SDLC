from neo4j import GraphDatabase
from dotenv import load_dotenv
import os

# - load connections from Neo4j
load_dotenv()
uri = os.getenv('NEO4J_URI', 'bolt://localhost:7687')
user = os.getenv('NEO4J_USER', 'neo4j')
password = os.getenv('NEO4J_PASSWORD')
driver = GraphDatabase.driver(uri, auth=(user, password))

query = """
MATCH ({id: $fileId})-[*]-(connected)
RETURN connected
"""

params = {
    "fileId": "file:C:/Users/dhruv/OneDrive/Desktop/Fall 2025/Externship CGI/DevAug360/testCSharpProject/services/DiscountService.cs"
}

rootFilePath = "C:/Users/dhruv/OneDrive/Desktop/Fall 2025/Externship CGI/DevAug360/testCSharpProject/services/DiscountService.cs"
adjacentFilePath = set()


with driver.session() as session:
    results = session.run(query, params)

    adjacent = []
    for record in results:
        adj_node = record["connected"]

        adjacent.append({
            "node": dict(adj_node)
        })

        if dict(adj_node)['file'] != rootFilePath:
            adjacentFilePath.add(dict(adj_node)['file'])

print("Adjacent Nodes and Relationships:\n")
for n in adjacent:
    print(n['node']['id'])
    print(n['node']['file'])
    print('------------------------------------')

print("root file path: ")
print(rootFilePath)

print("adjacent file paths: ")
for file in adjacentFilePath:
    print(file)

driver.close()