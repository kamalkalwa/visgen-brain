import asyncio
from typing import Dict, Any, List
from utils.logger import logger
import time

# logger = Logger(__name__, env='dev')

class MemoryModule:
    def __init__(self):
        self.short_term_memory = []
        self.working_memory = {}
        self.long_term_memory = {}
        self.stm_capacity = 7  # Miller's Law
        self.ltm_decay_rate = 0.99

    async def process(self, data: Dict[str, Any]) -> Dict[str, Any]:
        try:
            supported_types = data.get('supported_types')
            memory_data = data.get('input_data')

            logger.info(f"Performing {supported_types} operation on memory")

            if supported_types == 'store_memory':
                return await self.store_memory(memory_data)
            elif supported_types == 'retrieve_memory':
                return await self.retrieve_memory(memory_data)
            elif supported_types == 'forget_memory':
                return await self.forget_memory(memory_data)
            else:
                return {"error": f"Unsupported memory operation: {supported_types}"}
        except Exception as e:
            logger.error(f"Error in memory processing: {e}")
            return {"message": str(e), "status": "error"}
        
    async def store_memory(self, data: str) -> Dict[str, Any]:
        try:
            memory_type = await self.determine_memory_type(data)  # New line to determine memory type
            content = data

            logger.info(f"Storing memory: {content} in {memory_type} memory")

            if memory_type == 'short_term':
                if len(self.short_term_memory) >= self.stm_capacity:
                    self.short_term_memory.pop(0)
                self.short_term_memory.append(content)
            elif memory_type == 'long_term':
                key = data.get('key')
                self.long_term_memory[key] = {'content': content, 'strength': 1.0, 'last_access': time.time()}
            
            return {"message": f"Stored in {memory_type} memory", "status": "success"}
        except Exception as e:
            logger.error(f"Error in storing memory: {e}")
            return {"message": str(e), "status": "error"}

    async def determine_memory_type(self, data: str) -> str:
        # Placeholder for OpenAI API call to determine memory type
        # Implement the actual API call here
        # openai.api_key = os.getenv("OPENAI_API_KEY")
        # result = openai.chat.completions.create(
        #     model="gpt-4o-mini",
        #     messages=[{"role": "user", "content": f"You are a memory module. You are given a text input and you need to determine the type of memory to store the input in. Return the result in a dictionary with the following keys: 'memory_type'. text: {data}"}]
        # )
        #dummy data
        try:
            return 'short_term'  # or 'long_term' based on the response
        except Exception as e:
            logger.error(f"Error in determining memory type: {e}")
            return {"message": str(e), "status": "error"}

    async def retrieve_memory(self, data: Dict[str, Any]) -> Dict[str, Any]:
        try:
            memory_type = data.get('type', 'short_term')
        
            if memory_type == 'short_term':
                return {"memories": self.short_term_memory}
            elif memory_type == 'long_term':
                key = data.get('key')
                if key in self.long_term_memory:
                    memory = self.long_term_memory[key]
                    memory['strength'] *= self.ltm_decay_rate
                    memory['last_access'] = time.time()
                    return {"memory": memory['content'], "strength": memory['strength']}
                else:
                    return {"error": "Memory not found"}
        except Exception as e:
            logger.error(f"Error in retrieving memory: {e}")
            return {"message": str(e), "status": "error"}

    async def forget_memory(self, data: Dict[str, Any]) -> Dict[str, Any]:
        try:
            memory_type = data.get('type', 'short_term')
            
            if memory_type == 'short_term':
                self.short_term_memory = []
            elif memory_type == 'long_term':
                key = data.get('key')
                if key in self.long_term_memory:
                    del self.long_term_memory[key]
                else:
                    return {"error": "Memory not found"}
            
            return {"message": f"Forgot {memory_type} memory", "status": "success"}
        except Exception as e:
            logger.error(f"Error in forgetting memory: {e}")
            return {"message": str(e), "status": "error"}

    async def integrate_context(self, new_info: Dict[str, Any]):
        """
        Integrate new information into existing context across different memory types.
        """
        try:
            self.short_term_memory.append(new_info)
            if len(self.short_term_memory) > self.stm_capacity:
                self.short_term_memory.pop(0)
            
            for key, value in new_info.items():
                if self.is_important(key, value):
                    self.working_memory[key] = value
                if self.is_persistent(key, value):
                    self.long_term_memory[key] = value
        except Exception as e:
            logger.error(f"Error in integrating context: {e}")
            return {"message": str(e), "status": "error"}

    def is_important(self, key: str, value: Any) -> bool:
        # Implement logic to determine importance
        try:
            return True  # Placeholder for actual logic
        except Exception as e:
            logger.error(f"Error in determining importance: {e}")
            return False

    def is_persistent(self, key: str, value: Any) -> bool:
        # Implement logic to determine persistence
        try:
            return True  # Placeholder for actual logic
        except Exception as e:
            logger.error(f"Error in determining persistence: {e}")
            return False

    async def get_context(self) -> Dict[str, Any]:
        try:
            return {
                "short_term": self.short_term_memory,
                "working": self.working_memory,
                "long_term": self.long_term_memory
            }
        except Exception as e:
            logger.error(f"Error in getting context: {e}")
            return {"message": str(e), "status": "error"}

memory_module = MemoryModule()

async def handle_memory_task(data: Dict[str, Any]) -> Dict[str, Any]:
    return await memory_module.process(data)