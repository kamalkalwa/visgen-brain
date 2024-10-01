import openai
from typing import Dict, Any
from tools.base import Base
from utils.logger import logger
import os

class ChatGPT(Base):
    name = "chatgpt"
    description = "Use OpenAI's ChatGPT API to generate responses to questions and perform tasks"

    def __init__(self):
        super().__init__()
        self.client = openai.OpenAI()
        self.api_key = os.getenv("OPENAI_API_KEY")

    async def execute(self, action: str, **kwargs) -> Dict[str, Any]:
        logger.info(f"Performing ChatGPT action: {action} with kwargs: {kwargs}")
        try:
            if action == "generate_response":
                prompt = kwargs.get('prompt')
                response = self.client.chat.completions.create(
                    model="gpt-4o",
                    messages=[
                        {"role": "system", "content": "You are a helpful assistant."},
                        {"role": "user", "content": prompt}
                    ]
                )
                return {"status": "success", "action": "generate_response", "response": response.choices[0].message.content}
            else:
                response = self.client.chat.completions.create( 
                    model="gpt-4o",
                    messages=[
                        {"role": "system", "content": "You are a helpful assistant."},
                        {"role": "user", "content": prompt}
                    ]
                )
                return {"status": "success", "action": "generate_response", "response": response.choices[0].message.content}
        except Exception as e:
            return {"status": "error", "message": str(e)}