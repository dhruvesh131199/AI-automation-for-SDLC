# chroma_client_helper.py
import os
import logging
from typing import Tuple, Optional
import chromadb
from chromadb.config import Settings

logger = logging.getLogger(__name__)
logger.addHandler(logging.NullHandler())

class ChromaClientSingleton:
    """
    Singleton wrapper for chromadb.PersistentClient and a named collection.
    Call `get_client_and_collection()` to obtain (client, collection).
    """

    _instance = None

    def __init__(self, path: str, collection_name: str, allow_reset: bool = False):
        self.path = path
        self.collection_name = collection_name
        self.allow_reset = allow_reset
        self.client = None
        self.collection = None
        self._init_client()

    def _init_client(self):
        try:
            logger.info("Initializing ChromaDB client at %s", self.path)
            self.client = chromadb.PersistentClient(path=self.path, settings=Settings(allow_reset=self.allow_reset))
            # get_or_create_collection will raise if something's wrong
            self.collection = self.client.get_or_create_collection(name=self.collection_name)
            logger.info("ChromaDB collection ready: %s", self.collection_name)
        except Exception as exc:
            logger.exception("Failed to initialize ChromaDB client: %s", exc)
            raise

    @classmethod
    def get_instance(cls, path: Optional[str] = None, collection_name: Optional[str] = None, allow_reset: bool = False):
        """
        Returns singleton instance. First call should pass path & collection_name.
        Subsequent calls can omit or pass same values.
        """
        if cls._instance is None:
            if not path or not collection_name:
                raise ValueError("First call must supply path and collection_name")
            cls._instance = ChromaClientSingleton(path=path, collection_name=collection_name, allow_reset=allow_reset)
        return cls._instance

    def get_client_and_collection(self) -> Tuple[chromadb.PersistentClient, chromadb.api.models.Collection]:
        self.collection = self.client.get_or_create_collection(name=self.collection_name)
        return self.client, self.collection
