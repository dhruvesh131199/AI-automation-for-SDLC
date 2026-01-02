import sys
import os
from pathlib import Path

print(f"Current file: {__file__}")
print(f"Current dir: {os.getcwd()}")

# Show what we're adding to sys.path
project_path = str(Path(__file__).parent.parent.parent)
print(f"Adding to sys.path: {project_path}")
sys.path.insert(0, project_path)

print(f"\nsys.path:")
for p in sys.path[:5]:
    print(f"  - {p}")

print(f"\nChecking if components exists...")
components_path = os.path.join(project_path, "components")
print(f"Components path: {components_path}")
print(f"Exists: {os.path.exists(components_path)}")

if os.path.exists(components_path):
    print(f"Contents of components:")
    for f in os.listdir(components_path):
        print(f"  - {f}")

print(f"\nTrying to import...")
try:
    from components.neo4jmanager import Neo4jConnectionManager
    print("✅ Successfully imported Neo4jConnectionManager!")
    print(f"Class: {Neo4jConnectionManager}")
except Exception as e:
    print(f"❌ Import failed: {e}")
    import traceback
    traceback.print_exc()
