import os
import json
import google.generativeai as genai
from utils.logger import logger
import dotenv
dotenv.load_dotenv()

API_KEY = os.getenv("GEMINI_API_KEY")
genai.configure(api_key=API_KEY)

async def gemini_api_wrapper(prompt: str) -> str:
    try:    
        model = genai.GenerativeModel(model_name="gemini-1.5-pro-latest")
        response = model.generate_content(prompt)
        logger.info(f"Gemini API response: {response.text}")
        return response.text
    except Exception as e:
        logger.error(f"Error in Gemini API wrapper: {str(e)}")
        raise RuntimeError(f"Error in Gemini API wrapper: {str(e)}")

async def gemini_api_wrapper_json(prompt: str) -> str:
    try:    
        model = genai.GenerativeModel(model_name="gemini-1.5-pro-latest")
        response = model.generate_content(f"""{prompt}
        return only the json object, no additional data is needed, just the json object. no root object is needed. Expecting property name enclosed in double quotes
        """)
        logger.info(f"Gemini API response: {response.text}")
        if response.text.strip().startswith('```json'):
            return json.loads(response.text.strip().removeprefix('```json').removesuffix('```'))
        else:
            return json.loads(response.text)
    except Exception as e:
        logger.error(f"Error in Gemini API wrapper: {str(e)}")
        raise RuntimeError(f"Error in Gemini API wrapper: {str(e)}")