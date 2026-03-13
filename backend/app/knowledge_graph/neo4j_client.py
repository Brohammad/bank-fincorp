from __future__ import annotations

from dataclasses import dataclass

from neo4j import GraphDatabase

from app.config import settings


@dataclass(frozen=True)
class Neo4jClient:
    """Small, explicit Neo4j driver wrapper.

    Uses env vars from `app.config.settings`:
    - NEO4J_URI
    - NEO4J_USER
    - NEO4J_PASSWORD
    """

    uri: str
    user: str
    password: str
    database: str

    @classmethod
    def from_settings(cls) -> "Neo4jClient":
        return cls(settings.NEO4J_URI, settings.NEO4J_USER, settings.NEO4J_PASSWORD, settings.NEO4J_DATABASE)

    def driver(self):
        # Caller is responsible for closing the driver.
        return GraphDatabase.driver(self.uri, auth=(self.user, self.password))

    def session_kwargs(self) -> dict:
        # neo4j.Session(database=...) is supported by the driver.
        return {"database": self.database} if self.database else {}
