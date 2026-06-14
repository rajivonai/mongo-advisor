from __future__ import annotations
import pymongo
from pymongo import MongoClient

def connect(uri: str) -> MongoClient:
    client = MongoClient(uri, serverSelectionTimeoutMS=5000)
    client.admin.command("ping")
    return client

def server_status(client: MongoClient) -> dict:
    return client.admin.command("serverStatus")

def rs_status(client: MongoClient) -> dict | None:
    try:
        return client.admin.command("replSetGetStatus")
    except Exception:
        return None

def get_version(client: MongoClient) -> str:
    info = client.admin.command("buildInfo")
    return info.get("version", "unknown")
