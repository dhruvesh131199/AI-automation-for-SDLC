from neo4j import GraphDatabase
import os
from dotenv import load_dotenv
load_dotenv()

uri = os.getenv("NEO4J_URI", "neo4j://127.0.0.1:7687")
user = os.getenv("NEO4J_USER", "neo4j")
pwd = os.getenv("NEO4J_PASSWORD", "12345678910")
print("Testing Neo4j:", uri, user)
driver = GraphDatabase.driver(uri, auth=(user, pwd))
with driver.session() as s:
    r = s.run("RETURN 1 AS ok").single()
    print("Query result:", r["ok"])
driver.close()