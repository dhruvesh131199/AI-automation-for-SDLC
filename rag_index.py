"""
Hybrid RAG Index combining Semantic (ChromaDB) and Structural (Neo4j) search.

This module implements the "Scout & Reinforce" strategy:
- Semantic Search: Find code similar in meaning/purpose (ChromaDB vectors)
- Structural Search: Find code related by dependencies (Neo4j graph)

Usage:
    rag = RAGIndex()
    rag.add_document(path="src/Order.cs", text=code, metadata={...})
    results = rag.search(query="tax calculation", top_k=5)
"""

import os
from typing import List, Dict, Optional, Tuple
from pathlib import Path

# Conditional imports - fail gracefully if not installed
try:
    import chromadb
    from chromadb.config import Settings
    CHROMADB_AVAILABLE = True
except ImportError:
    CHROMADB_AVAILABLE = False
    print("[RAG WARNING] ChromaDB not available. Run: pip install chromadb")

try:
    from neo4j import GraphDatabase
    NEO4J_AVAILABLE = True
except ImportError:
    NEO4J_AVAILABLE = False
    print("[RAG WARNING] Neo4j not available. Run: pip install neo4j")


class RAGIndex:
    """
    Hybrid RAG system for intelligent code retrieval.
    
    Combines:
    1. Semantic Search (ChromaDB) - Find similar code by meaning
    2. Structural Search (Neo4j) - Find related code by dependencies
    
    Falls back to simple in-memory search if dependencies not available.
    """
    
    def __init__(self, 
                 chroma_persist_dir: str = "./data/chroma_db",
                 neo4j_uri: Optional[str] = None,
                 neo4j_user: Optional[str] = None,
                 neo4j_password: Optional[str] = None,
                 embedding_model: str = "all-MiniLM-L6-v2"):
        """
        Initialize the hybrid RAG system.
        
        Args:
            chroma_persist_dir: Where to store ChromaDB data
            neo4j_uri: Neo4j connection URI (e.g., bolt://localhost:7687)
            neo4j_user: Neo4j username
            neo4j_password: Neo4j password
            embedding_model: Sentence transformer model for embeddings
        """
        self.chroma_persist_dir = chroma_persist_dir
        self.embedding_model = embedding_model
        
        # Initialize semantic search (ChromaDB)
        self.chroma_client = None
        self.collection = None
        if CHROMADB_AVAILABLE:
            self._init_chromadb()
        else:
            print("[RAG] Running in fallback mode (no ChromaDB)")
            self.docs = []  # Simple fallback storage
        
        # Initialize structural search (Neo4j)
        self.neo4j_driver = None
        if NEO4J_AVAILABLE and neo4j_uri:
            self._init_neo4j(neo4j_uri, neo4j_user, neo4j_password)
        else:
            print("[RAG] Structural indexing disabled (no Neo4j)")
    
    def _init_chromadb(self):
        """Initialize ChromaDB for semantic search."""
        try:
            # Create persist directory if needed
            Path(self.chroma_persist_dir).mkdir(parents=True, exist_ok=True)
            
            # Initialize ChromaDB client with persistence
            self.chroma_client = chromadb.Client(Settings(
                persist_directory=self.chroma_persist_dir,
                anonymized_telemetry=False
            ))
            
            # Get or create collection for code chunks
            self.collection = self.chroma_client.get_or_create_collection(
                name="code_chunks",
                metadata={"description": "Code chunks for semantic search"}
            )
            
            print(f"[RAG] ChromaDB initialized: {self.collection.count()} documents indexed")
        except Exception as e:
            print(f"[RAG ERROR] Failed to initialize ChromaDB: {e}")
            self.chroma_client = None
            self.collection = None
    
    def _init_neo4j(self, uri: str, user: str, password: str):
        """Initialize Neo4j for structural analysis."""
        try:
            self.neo4j_driver = GraphDatabase.driver(uri, auth=(user, password))
            # Test connection
            with self.neo4j_driver.session() as session:
                result = session.run("RETURN 1 as test")
                result.single()
            print(f"[RAG] Neo4j connected: {uri}")
        except Exception as e:
            print(f"[RAG WARNING] Neo4j connection failed: {e}")
            self.neo4j_driver = None
    
    def add_document(self, path: str, text: str, metadata: Optional[Dict] = None, neo4j_statements: Optional[List[Tuple[str, Dict]]] = None):
        """
        Add a code document to both semantic and structural indexes.
        
        Args:
            path: File path (used as document ID)
            text: Code content
            metadata: Additional metadata (language, class_name, etc.)
            neo4j_statements: Optional list of Neo4j Cypher statements and parameters
        """
        metadata = metadata or {}
        metadata['filePath'] = path
        
        # Add to semantic index (ChromaDB)
        if self.collection:
            try:
                self.collection.add(
                    documents=[text],
                    metadatas=[metadata],
                    ids=[path]
                )
            except Exception as e:
                print(f"[RAG ERROR] Failed to add to ChromaDB: {e}")
        else:
            # Fallback: in-memory storage
            self.docs.append((path, text, metadata))
        
        # Add to structural index (Neo4j)
        if self.neo4j_driver:
            self._add_to_neo4j(path, text, metadata, neo4j_statements)
    
    def _add_to_neo4j(self, path: str, text: str, metadata: Dict, neo4j_statements: List[Tuple[str, Dict]] = None):
        """
        Add code structure to Neo4j graph.
        
        Args:
            path: File path
            text: File content
            metadata: File metadata
            neo4j_statements: List of (cypher_query, parameters) tuples from code chunker
        """
        try:
            print(f"\n[DEBUG] Processing file: {path}")
            print(f"[DEBUG] Metadata: {metadata}")
            print(f"[DEBUG] Number of Neo4j statements: {len(neo4j_statements) if neo4j_statements else 0}")
            
            with self.neo4j_driver.session() as session:
                # Create file node
                print("[DEBUG] Creating file node...")
                session.run("""
                    MERGE (f:File {path: $path})
                    SET f.language = $language,
                        f.size = $size
                """, path=path, language=metadata.get('language', 'unknown'),
                     size=len(text))
                
                # Execute relationship statements from code chunker
                if neo4j_statements:
                    print("[DEBUG] Processing relationship statements...")
                    for i, (cypher, params) in enumerate(neo4j_statements):
                        try:
                            print(f"[DEBUG] Executing statement {i + 1}:")
                            print(f"[DEBUG] Cypher: {cypher}")
                            print(f"[DEBUG] Params: {params}")
                            session.run(cypher, params)
                        except Exception as e:
                            print(f"[RAG WARNING] Failed to create relationship: {e}")
                            print(f"[DEBUG] Failed statement details:")
                            print(f"[DEBUG] Cypher: {cypher}")
                            print(f"[DEBUG] Params: {params}")
                            continue
                else:
                    print("[DEBUG] No relationship statements to process")
                
                print(f"[RAG] Indexed file structure in Neo4j: {path}")
        except Exception as e:
            print(f"[RAG ERROR] Neo4j indexing failed: {e}")
            print(f"[DEBUG] Full error details: {str(e)}")
    
    def search(self, query: str, top_k: int = 5, include_structural: bool = False) -> List[Dict]:
        """
        Search for relevant code using hybrid approach.
        
        Args:
            query: Search query (natural language or code snippet)
            top_k: Number of results to return
            include_structural: Also search Neo4j graph
        
        Returns:
            List of results with format:
            [
                {
                    "document": "code content",
                    "metadata": {"filePath": "...", "score": 0.85},
                    "score": 0.85
                }
            ]
        """
        results = []
        
        # 1. Semantic search (primary)
        if self.collection:
            results = self._semantic_search(query, top_k)
        else:
            # Fallback to simple substring matching
            results = self._fallback_search(query, top_k)
        
        # 2. Structural search (optional enhancement)
        if include_structural and self.neo4j_driver:
            structural_results = self._structural_search(query, top_k)
            # Merge results (deduplicate by path)
            paths_seen = {r['metadata']['filePath'] for r in results}
            for sr in structural_results:
                if sr['metadata']['filePath'] not in paths_seen:
                    results.append(sr)
        
        return results[:top_k]
    
    def _semantic_search(self, query: str, top_k: int) -> List[Dict]:
        """Perform semantic search using ChromaDB."""
        try:
            results = self.collection.query(
                query_texts=[query],
                n_results=top_k
            )
            
            # Convert ChromaDB format to our standard format
            formatted = []
            if results['documents'] and results['documents'][0]:
                for i, doc in enumerate(results['documents'][0]):
                    metadata = results['metadatas'][0][i] if results['metadatas'] else {}
                    distance = results['distances'][0][i] if results['distances'] else 0.0
                    # Convert distance to similarity score (lower distance = higher similarity)
                    score = 1.0 / (1.0 + distance)
                    
                    formatted.append({
                        "document": doc,
                        "metadata": {**metadata, "score": score},
                        "score": score
                    })
            
            return formatted
        except Exception as e:
            print(f"[RAG ERROR] Semantic search failed: {e}")
            return []
    
    def _structural_search(self, query: str, top_k: int) -> List[Dict]:
        """
        Perform structural search using Neo4j.
        
        PLACEHOLDER: In production, this would:
        - Parse query for class/method names
        - Traverse dependency graph
        - Find related files by call chains, inheritance, etc.
        """
        try:
            with self.neo4j_driver.session() as session:
                # Placeholder query - just return some files
                result = session.run("""
                    MATCH (f:File)
                    WHERE f.path CONTAINS $query
                    RETURN f.path as path
                    LIMIT $limit
                """, query=query.split()[0] if query else "", limit=top_k)
                
                return [
                    {
                        "document": "",  # Would need to fetch from storage
                        "metadata": {"filePath": record["path"], "score": 0.5},
                        "score": 0.5
                    }
                    for record in result
                ]
        except Exception as e:
            print(f"[RAG ERROR] Structural search failed: {e}")
            return []
    
    def _fallback_search(self, query: str, top_k: int) -> List[Dict]:
        """Simple fallback search using substring matching."""
        lower_q = query.lower()
        candidates = []
        
        for path, text, metadata in self.docs:
            score = 0
            if lower_q in text.lower():
                score += 10
            # Count word occurrences
            for w in lower_q.split():
                score += text.lower().count(w)
            
            if score > 0:
                candidates.append({
                    "document": text,
                    "metadata": {**metadata, "score": score},
                    "score": score
                })
        
        candidates.sort(key=lambda x: x['score'], reverse=True)
        return candidates[:top_k]
    
    def clear(self):
        """Clear all indexed documents (useful for re-indexing)."""
        if self.collection:
            try:
                # Delete and recreate collection
                self.chroma_client.delete_collection(name="code_chunks")
                self.collection = self.chroma_client.create_collection(
                    name="code_chunks",
                    metadata={"description": "Code chunks for semantic search"}
                )
                print("[RAG] ChromaDB collection cleared")
            except Exception as e:
                print(f"[RAG ERROR] Failed to clear ChromaDB: {e}")
        
        if self.neo4j_driver:
            try:
                with self.neo4j_driver.session() as session:
                    session.run("MATCH (n) DETACH DELETE n")
                print("[RAG] Neo4j graph cleared")
            except Exception as e:
                print(f"[RAG ERROR] Failed to clear Neo4j: {e}")
        
        # Clear fallback storage
        self.docs = []
    
    def close(self):
        """Close connections."""
        if self.neo4j_driver:
            self.neo4j_driver.close()
            print("[RAG] Neo4j connection closed")
