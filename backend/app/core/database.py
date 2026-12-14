"""MongoDB connection manager and index setup for Lunance v2."""

from __future__ import annotations

import logging
from typing import Optional

from pymongo import ASCENDING, DESCENDING, MongoClient
from pymongo.database import Database

from .config import get_settings

logger = logging.getLogger(__name__)


class DatabaseManager:
    def __init__(self) -> None:
        self._client: Optional[MongoClient] = None
        self._db: Optional[Database] = None

    def connect(self, mongodb_url: Optional[str] = None, db_name: Optional[str] = None) -> Database:
        settings = get_settings()
        url = mongodb_url or settings.MONGODB_URL
        name = db_name or settings.DATABASE_NAME

        if self._client is None:
            self._client = MongoClient(url, serverSelectionTimeoutMS=5000, tz_aware=True)
            # Verify connectivity
            self._client.admin.command("ping")
            logger.info("Connected to MongoDB at %s", url)

        self._db = self._client[name]
        self._ensure_indexes(self._db)
        return self._db

    def _ensure_indexes(self, db: Database) -> None:
        db.users.create_index([("username", ASCENDING)], unique=True)
        db.users.create_index([("email", ASCENDING)], unique=True)

        db.transactions.create_index([("user_id", ASCENDING), ("date", DESCENDING)])
        db.transactions.create_index([("user_id", ASCENDING), ("type", ASCENDING), ("category", ASCENDING)])

        db.goals.create_index([("user_id", ASCENDING), ("status", ASCENDING)])

        db.chat_sessions.create_index([("user_id", ASCENDING), ("updated_at", DESCENDING)])
        db.chat_messages.create_index([("session_id", ASCENDING), ("timestamp", ASCENDING)])
        db.pending_actions.create_index([("user_id", ASCENDING), ("status", ASCENDING)])

    @property
    def db(self) -> Database:
        if self._db is None:
            return self.connect()
        return self._db

    def is_connected(self) -> bool:
        if self._client is None:
            return False
        try:
            self._client.admin.command("ping")
            return True
        except Exception:
            return False

    def close(self) -> None:
        if self._client is not None:
            self._client.close()
            self._client = None
            self._db = None


db_manager = DatabaseManager()


def get_db() -> Database:
    return db_manager.db
