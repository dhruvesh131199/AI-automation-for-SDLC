from nodesandRelations.nodesRelationCreatorMain import NodesRelationCreatorMain
import sys
import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Get project path from environment and add to sys.path
project_path = os.getenv('PROJECT_PATH')
sys.path.insert(0, project_path)

from components.neo4jmanager import Neo4jConnectionManager

# Get configuration from environment variables
project_path = os.getenv('TARGET_REPO_PATH', 'eShopOnWeb')
if not os.path.exists(project_path):
    raise ValueError(f"Project path not found: {project_path}. Please set TARGET_REPO_PATH in .env")

# Neo4j operations
def initialize_neo4j():
    """Initialize Neo4j connection using the connection manager"""
    try:
        return Neo4jConnectionManager.get_instance()
    except Exception as e:
        print(f"❌ Failed to initialize Neo4j: {e}")
        return None

# --- Clear all data ---
def clear_database(tx):
    tx.run("MATCH (n) DETACH DELETE n")
    print("🧹 Database cleared.")

def add_nodes(tx, nodes):
    """
    Adds all nodes, dynamically setting all their properties (no APOC).
    Runs one query per node to handle arbitrary keys.
    """
    for node in nodes:
        props = {k: v for k, v in node.items() if k != "id"}  # all props except id

        # Build SET clause dynamically
        set_clause = ", ".join([f"n.{key} = ${key}" for key in props.keys()])

        query = f"""
        MERGE (n {{id: $id}})
        SET {set_clause}
        """

        tx.run(query, id=node["id"], **props)



def add_relations(tx, relations):
    for rel in relations:
        relation_type = rel["relation"]  # e.g., Calls / Has / Contains
        # Sanitize relation type (must be uppercase and valid for Cypher)
        relation_type = relation_type.replace(" ", "_").upper()

        query = f"""
        MERGE (a {{id: $from_id}})
        MERGE (b {{id: $to_id}})
        MERGE (a)-[r:{relation_type}]->(b)
        """
        tx.run(query, from_id=rel["from"], to_id=rel["to"])

def neo4j_indexing():
    # Initialize Neo4j connection

    print(f"🔍 Analyzing project: {project_path}")

    ##Getting the nodes and relations####################
    creator = NodesRelationCreatorMain(project_path)

    all_nodes, all_relations = creator.getNodesAndRelations()
    print("✨ Analysis complete!")
    print(f"📊 Total Nodes Created: {len(all_nodes)}")
    print(f"🔗 Total Relations Created: {len(all_relations)}")
    ##########################################################
    
    neo4j = initialize_neo4j()
    
    if neo4j:
        try:
            with neo4j.get_session_context() as session:
                print("🗑️ Clearing existing data...")
                session.execute_write(clear_database)
                
                print("📥 Adding nodes...")
                session.execute_write(add_nodes, all_nodes)
                
                print("🔗 Creating relationships...")
                session.execute_write(add_relations, all_relations)
                
                print("✅ All nodes and relationships successfully added!")
        except Exception as e:
            print(f"❌ Error while writing to Neo4j: {e}")

if __name__ == "__main__":
    print("Running the main code...")
    neo4j_indexing()
