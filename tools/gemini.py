import google.generative_ai
from typing import Dict, Any
from tools.base import Base
from utils.logger import logger
import os

API_KEY = os.getenv("GEMINI_API_KEY")

class Gemini(Base):
    name = "gemini"
    description = "Use Google's Gemini API to generate responses to questions and perform tasks"
    def __init__(self):
        super().__init__()
        self.client = google.generative_ai.GenerativeModel(
            model_name="gemini-1.5-pro-latest",
            api_key=API_KEY
        )
    async def execute(self, action: str, **kwargs) -> Dict[str, Any]:
        logger.info(f"Performing Gemini action: {action} with kwargs: {kwargs}")
        try:
            if action == "generate_response":
                prompt = kwargs.get('prompt')
                response = self.client.generate_response(prompt)
                return {"status": "success", "action": "generate_response", "response": response}
            else:
                response = self.client.generate_response(prompt)
                return {"status": "success", "action": "generate_response", "response": response}
        except Exception as e:
            return {"status": "error", "message": str(e)}