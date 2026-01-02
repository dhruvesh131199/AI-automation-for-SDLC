import os
from dotenv import load_dotenv

# explicit .env path (project root)
env_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env")
print("DEBUG: Looking for .env at", env_path)
load_dotenv(env_path)

print("CWD:", os.getcwd())
print("TARGET_REPO_PATH:", os.getenv("TARGET_REPO_PATH"))
print("Exists:", os.path.exists(os.getenv("TARGET_REPO_PATH") or ""))