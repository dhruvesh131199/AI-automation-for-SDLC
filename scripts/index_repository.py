"""
Repository Indexing Script

This script indexes a C# repository into the RAG system (ChromaDB + Neo4j).
Run this before using DevAug 360 to build the knowledge base.

Usage:
    python -m scripts.index_repository --repo-path C:\\Projects\\eShopOnWeb
"""

import os
import sys
import argparse
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from dotenv import load_dotenv
from rag_index import RAGIndex
from indexing.code_chunker import CodeChunker
from tqdm import tqdm

load_dotenv()


def index_repository(repo_path: str, 
                     extensions: list = ['.cs'],
                     exclude_patterns: list = ['bin', 'obj', 'packages', 'node_modules']):
    """
    Index all code files in a repository.
    
    Args:
        repo_path: Path to repository root
        extensions: File extensions to index
        exclude_patterns: Directories to exclude
    """
    print("=" * 80)
    print("  DevAug 360 - Repository Indexer")
    print("=" * 80)
    print(f"\nTarget Repository: {repo_path}")
    print(f"File Extensions: {', '.join(extensions)}")
    print(f"Excluding: {', '.join(exclude_patterns)}\n")
    
    if not os.path.exists(repo_path):
        print(f"ERROR: Repository path not found: {repo_path}")
        return False
    
    # Initialize components
    print("[1/4] Initializing RAG system...")
    neo4j_uri = os.getenv('NEO4J_URI')
    neo4j_user = os.getenv('NEO4J_USER')
    neo4j_password = os.getenv('NEO4J_PASSWORD')
    
    rag = RAGIndex(
        chroma_persist_dir=os.getenv('CHROMA_PERSIST_DIRECTORY', './data/chroma_db'),
        neo4j_uri=neo4j_uri,
        neo4j_user=neo4j_user,
        neo4j_password=neo4j_password,
        embedding_model=os.getenv('CHROMA_EMBEDDING_MODEL', 'all-MiniLM-L6-v2')
    )
    
    print("[2/4] Initializing code chunker...")
    chunker = CodeChunker()
    
    # Clear existing index
    clear = input("\nClear existing index? (y/N): ").strip().lower()
    if clear == 'y':
        print("[3/4] Clearing existing index...")
        rag.clear()
    else:
        print("[3/4] Keeping existing index (will add new documents)...")
    
    # Scan repository
    print("[4/4] Scanning and indexing files...")
    
    all_files = []
    for root, dirs, files in os.walk(repo_path):
        # Filter out excluded directories
        dirs[:] = [d for d in dirs if not any(pattern in d for pattern in exclude_patterns)]
        
        for file in files:
            if any(file.endswith(ext) for ext in extensions):
                all_files.append(os.path.join(root, file))
    
    print(f"\nFound {len(all_files)} files to index\n")
    
    # Index files with progress bar
    total_chunks = 0
    failed_files = []
    
    for file_path in tqdm(all_files, desc="Indexing", unit="file"):
        try:
            # Chunk the file
            chunks = chunker.chunk_file(file_path)
            
            # Add each chunk to RAG
            for chunk in chunks:
                rag.add_document(
                    path=chunk['metadata'].get('filePath', file_path),
                    text=chunk['text'],
                    metadata=chunk['metadata']
                )
            
            total_chunks += len(chunks)
            
        except Exception as e:
            failed_files.append((file_path, str(e)))
            tqdm.write(f"  ⚠️  Failed: {file_path} - {e}")
    
    # Summary
    print("\n" + "=" * 80)
    print("  Indexing Complete!")
    print("=" * 80)
    print(f"\n✅ Successfully indexed: {len(all_files) - len(failed_files)} files")
    print(f"📦 Total chunks created: {total_chunks}")
    print(f"❌ Failed files: {len(failed_files)}")
    
    if failed_files:
        print("\nFailed Files:")
        for file, error in failed_files[:10]:  # Show first 10
            print(f"  - {file}: {error}")
        if len(failed_files) > 10:
            print(f"  ... and {len(failed_files) - 10} more")
    
    print(f"\n💾 Index stored in: {rag.chroma_persist_dir}")
    print("\n✨ Ready to use DevAug 360!\n")
    
    # Close connections
    rag.close()
    
    return True


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Index a code repository for DevAug 360"
    )
    parser.add_argument(
        '--repo-path',
        type=str,
        default=os.getenv('TARGET_REPO_PATH'),
        help='Path to repository root (or set TARGET_REPO_PATH in .env)'
    )
    parser.add_argument(
        '--extensions',
        type=str,
        nargs='+',
        default=['.cs'],
        help='File extensions to index (default: .cs)'
    )
    parser.add_argument(
        '--exclude',
        type=str,
        nargs='+',
        default=['bin', 'obj', 'packages', 'node_modules'],
        help='Directories to exclude'
    )
    
    args = parser.parse_args()
    
    if not args.repo_path:
        print("ERROR: Repository path not specified.")
        print("Use --repo-path or set TARGET_REPO_PATH in .env")
        sys.exit(1)
    
    success = index_repository(
        repo_path=args.repo_path,
        extensions=args.extensions,
        exclude_patterns=args.exclude
    )
    
    sys.exit(0 if success else 1)


if __name__ == '__main__':
    main()
