from dotenv import load_dotenv
import os
import sys

# Get project path from environment and add to sys.path
load_dotenv()
project_path = os.getenv('PROJECT_PATH')
sys.path.insert(0, project_path)

from components.neo4jmanager import Neo4jConnectionManager

class Neo4jAdjacentFetcher:
    """Fetch adjacent nodes for a given file ID from Neo4j."""

    def __init__(self):
        load_dotenv()

        #self.uri = uri or os.getenv("NEO4J_URI", "bolt://localhost:7687")
        #self.user = user or os.getenv("NEO4J_USER", "neo4j")
        #self.password = password or os.getenv("NEO4J_PASSWORD")

        try:
            neo4j = Neo4jConnectionManager.get_instance()
            self.driver = neo4j._driver
        except Exception as e:
            raise RuntimeError(f"Failed to connect to Neo4j: {e}")

    def close(self):
        if self.driver:
            self.driver.close()

    def get_adjacent_nodes(self, node_id):
        """Return all nodes connected to the specified file ID."""
        if not node_id:
            raise ValueError("node_id cannot be empty")

        query = f"MATCH ({{id: \"{node_id}\"}})-[*]-(connected) RETURN connected"

        root_query = f"MATCH (n {{id: \"{node_id}\"}}) RETURN n"
        print(root_query)

        try:
            with self.driver.session() as session:
                root_result = session.run(root_query)
                root_result = root_result.single()
                root_result = dict(root_result['n'])
                root_file = root_result['file']
                results = session.run(query)
                nodes = []
                for i in results:
                    if dict(i['connected'])['file'] != root_file:
                        nodes.append(dict(i['connected']))
                        

                print(nodes)
        except Exception as e:
            raise RuntimeError(f"Error executing Neo4j query: {e}")

        return {
            "root": root_result,          # full dict including file path
            "root_file": root_file,     # convenience
            "adjacent": nodes        # list of nodes with file paths
        }
        

# ------------------------------
# Standalone usage (optional)
# ------------------------------
if __name__ == "__main__":
    fetcher = Neo4jAdjacentFetcher()
    file_id = "method:C:/Users/dhruv/OneDrive/Desktop/Fall 2025/Externship CGI/DevAug360/testCSharpProject/services/DiscountService.cs/DiscountService.ApplyDiscount"
    node_id = "method:C:/Users/dhruv/OneDrive/Desktop/Fall 2025/Externship CGI/DevAug360/testCSharpProject/services/DiscountService.cs/DiscountService.ApplyDiscount"
    fetcher.get_adjacent_nodes(node_id)

    # print("\nROOT FILE:")
    # print(result["root"])
    # print("\nADJACENT FILES:")
    # for f in result["adjacent"]:
    #     print(" -", f)

    fetcher.close()
