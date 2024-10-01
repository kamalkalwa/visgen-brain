from typing import Dict, Any
from pymongo import MongoClient
from bson.objectid import ObjectId
from tools.base import Base
from utils.logger import logger

class Database(Base):
    name = "database"
    description = "Perform database operations using MongoDB such as query, insert, update, and delete"

    def __init__(self, connection_string: str, db_name: str):
        super().__init__()
        self.client = MongoClient(connection_string)
        self.db = self.client[db_name]

    async def execute(self, action: str, **kwargs) -> Dict[str, Any]:
        logger.info(f"Performing database action: {action} with kwargs: {kwargs}")
        try:
            action_map = {
                "query": self.query,
                "insert": self.insert,
                "update": self.update,
                "delete": self.delete
            }

            if action in action_map:
                return await action_map[action](**kwargs)
            else:
                raise ValueError(f"Unknown database action: {action}")
        except Exception as e:
            return {"status": "error", "message": str(e)}

    async def query(self, **kwargs) -> Dict[str, Any]:
        collection_name = kwargs.get('collection')
        query = kwargs.get('query', {})
        projection = kwargs.get('projection', None)
        limit = kwargs.get('limit', 0)

        collection = self.db[collection_name]
        cursor = collection.find(query, projection).limit(limit)
        results = list(cursor)

        # Convert ObjectId to string for JSON serialization
        for result in results:
            if '_id' in result:
                result['_id'] = str(result['_id'])

        return {"status": "success", "action": "query", "results": results}

    async def insert(self, **kwargs) -> Dict[str, Any]:
        collection_name = kwargs.get('collection')
        document = kwargs.get('document')

        collection = self.db[collection_name]
        result = collection.insert_one(document)

        return {"status": "success", "action": "insert", "inserted_id": str(result.inserted_id)}

    async def update(self, **kwargs) -> Dict[str, Any]:
        collection_name = kwargs.get('collection')
        query = kwargs.get('query')
        update = kwargs.get('update')
        upsert = kwargs.get('upsert', False)

        collection = self.db[collection_name]
        result = collection.update_many(query, update, upsert=upsert)

        return {
            "status": "success", 
            "action": "update", 
            "matched_count": result.matched_count,
            "modified_count": result.modified_count,
            "upserted_id": str(result.upserted_id) if result.upserted_id else None
        }

    async def delete(self, **kwargs) -> Dict[str, Any]:
        collection_name = kwargs.get('collection')
        query = kwargs.get('query')

        collection = self.db[collection_name]
        result = collection.delete_many(query)

        return {"status": "success", "action": "delete", "deleted_count": result.deleted_count}

    def __del__(self):
        self.client.close()