# memory.py
import redis

class MemoryModule:
    def __init__(self):
        self.short_term_memory = redis.Redis(host='localhost', port=6379, db=0)
        self.long_term_memory = redis.Redis(host='localhost', port=6379, db=1)
        self.associative_memory = redis.Redis(host='localhost', port=6379, db=2)

    def store_short_term(self, key, value, expiry):
        self.short_term_memory.set(key, value, ex=expiry)

    def store_long_term(self, key, value):
        self.long_term_memory.set(key, value)

    def retrieve(self, key):
        value = self.short_term_memory.get(key)
        if value is None:
            value = self.long_term_memory.get(key)
        return value

    def associate(self, key1, key2):
        self.associative_memory.sadd(key1, key2)
        self.associative_memory.sadd(key2, key1)

    def retrieve_associated(self, key):
        return list(self.associative_memory.smembers(key))