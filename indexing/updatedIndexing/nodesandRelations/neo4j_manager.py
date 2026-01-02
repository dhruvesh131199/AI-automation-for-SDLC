"""
Neo4j connection manager for the indexing system.
Provides a centralized way to handle Neo4j connections and sessions.
"""

from typing import Optional
from neo4j import GraphDatabase, Session, Driver
import os
from dotenv import load_dotenv

class sNeo4jConnectionManager:
    """
    Singleton class to manage Neo4j database connections.
    Usage:
        # Get connection manager instance
        neo4j = Neo4jConnectionManager.get_instance()
        
        # Use in a with statement for automatic session management
        with neo4j.get_session() as session:
            session.run("CREATE (n:Node {name: $name})", name="example")
            
        # Or get a session manually (remember to close it!)
        session = neo4j.get_session()
        try:
            session.run("CREATE (n:Node {name: $name})", name="example")
        finally:
            session.close()
    """
    
    _instance = None
    
    @classmethod
    def get_instance(cls) -> 'Neo4jConnectionManager':
        """Get the singleton instance of the connection manager."""
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance
    
    def __init__(self):
        """Initialize Neo4j connection using environment variables."""
        if Neo4jConnectionManager._instance is not None:
            raise Exception("This class is a singleton. Use get_instance() instead.")
        
        load_dotenv()  # Load environment variables from .env file
        
        self._driver: Optional[Driver] = None
        self._init_driver()
    
    def _init_driver(self):
        """Initialize the Neo4j driver with credentials from environment variables."""
        try:
            uri = os.getenv('NEO4J_URI', 'bolt://localhost:7687')
            user = os.getenv('NEO4J_USER', 'neo4j')
            password = os.getenv('NEO4J_PASSWORD')
            
            if not password:
                raise ValueError("NEO4J_PASSWORD environment variable not set")
            
            self._driver = GraphDatabase.driver(uri, auth=(user, password))
            
            # Test connection
            with self._driver.session() as session:
                result = session.run("RETURN 1 as test")
                result.single()
            print(f"[Neo4j] Successfully connected to {uri}")
            
        except Exception as e:
            print(f"[Neo4j] Failed to initialize connection: {str(e)}")
            if self._driver:
                self._driver.close()
            self._driver = None
            raise
    
    def get_session(self) -> Session:
        """
        Get a new Neo4j session.
        Remember to close the session when done!
        Better to use with get_session_context() in a 'with' statement.
        """
        if not self._driver:
            raise Exception("Neo4j driver not initialized")
        return self._driver.session()
    
    def get_session_context(self):
        """
        Get a session context manager for use in 'with' statements.
        Usage:
            with neo4j.get_session_context() as session:
                session.run("CREATE (n:Node {name: $name})", name="example")
        """
        if not self._driver:
            raise Exception("Neo4j driver not initialized")
        return self._driver.session()
    
    def close(self):
        """Close the Neo4j driver and clean up."""
        if self._driver:
            self._driver.close()
            self._driver = None
            print("[Neo4j] Connection closed")
    
    def __del__(self):
        """Ensure driver is closed when object is destroyed."""
        self.close()

# Example usage and testing
def test_connection():
    """Test the Neo4j connection manager."""
    try:
        # Get manager instance
        neo4j = Neo4jConnectionManager.get_instance()
        
        # Test using context manager
        with neo4j.get_session_context() as session:
            result = session.run("RETURN 'Hello from Neo4j' as message")
            message = result.single()["message"]
            print(f"[Neo4j Test] {message}")
            
        return True
    except Exception as e:
        print(f"[Neo4j Test] Failed: {str(e)}")
        return False

if __name__ == "__main__":
    test_connection()