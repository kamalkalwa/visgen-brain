import os
import asyncio
from dotenv import load_dotenv
from typing import Dict, Any, List
from PIL import Image
import io
import base64
import numpy as np
from utils.logger import logger
import cv2
import pytesseract
from transformers import pipeline
import torch
from .data_models import ModuleMessageType, MessageType
import openai
from utils.gemini import gemini_api_wrapper

load_dotenv()
# logger = Logger(__name__, env='dev')  # or 'prod' for production

class PerceptionModule:
    """Handles processing and analysis of visual, auditory, and textual inputs."""

    def __init__(self):
        # Access the TASK key directly from the PERCEPTION dictionary
        self.supported_types = ModuleMessageType.PERCEPTION[MessageType.TASK]  # Corrected line
        self.attention_threshold = 0.5
        self.short_term_memory: List[Dict[str, Any]] = []
        self.long_term_memory: Dict[str, List[Dict[str, Any]]] = {}
        self.sentiment_analyzer = self._initialize_sentiment_analyzer()

    @staticmethod
    def _initialize_sentiment_analyzer():
        try:
            return pipeline("sentiment-analysis", 
                            model="distilbert/distilbert-base-uncased-finetuned-sst-2-english", 
                        revision="af0f99b",
                        device=0 if torch.cuda.is_available() else -1)
        except Exception as e:
            logger.error(f"Failed to initialize sentiment analyzer: {e}")
            raise

    async def process(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Process input data based on its type.

        Args:
            data: A dictionary containing the input data and metadata.

        Returns:
            A dictionary containing the processing results and interpretation.

        Raises:
            ValueError: If the input type is not supported.
        """
        try:
            logger.info(f"Received data: {data}")
            input_type = data.get('supported_types')
            input_data = data.get('input_data')
            context = data.get('context', {})

            if input_type not in self.supported_types:
                raise ValueError(f"Unsupported input type: {input_type}")

            logger.info(f"Processing {input_type} input")

            # if not self.pay_attention(input_data, context):
            #     logger.info("Input did not pass attention threshold")
            #     return {"result": "Input did not capture attention", "attention": False}

            result = await self._process_by_type(input_type, input_data)
            self.update_memory(input_type, result)
            interpretation = self.interpret_results(result, context)

            return {"result": result, "interpretation": interpretation, "attention": True}
        except Exception as e:
            logger.error(f"Error processing input: {str(e)}")
            raise

    async def _process_by_type(self, input_type: str, input_data: Any) -> Dict[str, Any]:
        try:
            if input_type == 'process_visual_input':
                return await self.process_visual(input_data)
            elif input_type == 'process_auditory_input':
                return await self.process_auditory(input_data)
            elif input_type == 'process_textual_input':
                return await self.process_textual(input_data)
        except Exception as e:
            logger.error(f"Error processing input by type: {str(e)}")
            raise

    def pay_attention(self, input_data: Any, context: Dict[str, Any]) -> bool:
        """Determine if the input should be processed based on attention mechanism."""
        try:
            importance_score = self.calculate_importance(input_data, context)
            return importance_score > self.attention_threshold
        except Exception as e:
            logger.error(f"Error determining attention: {str(e)}")
            raise

    def calculate_importance(self, input_data: Any, context: Dict[str, Any]) -> float:
        # Example logic to calculate importance
        try:
            return np.random.random()  # Replace with actual logic
        except Exception as e:
            logger.error(f"Error calculating importance: {str(e)}")
            raise

    async def process_visual(self, image_data: str) -> Dict[str, Any]:
        """Process visual input data."""
        try:
            image_array = self._decode_image(image_data)
            color_analysis = self.analyze_colors(image_array)
            object_detection = await self.detect_objects(image_array)
            text_in_image = self.extract_text_from_image(image_array)

            result = {
                "color_analysis": color_analysis,
                "detected_objects": object_detection,
                "text_in_image": text_in_image
            }

            logger.info(f"Processed visual input: {result}")
            return result
        except Exception as e:
            logger.error(f"Error processing visual input: {str(e)}")
            raise

    @staticmethod
    def _decode_image(image_data: str) -> np.ndarray:
        try:
            image_bytes = base64.b64decode(image_data)
            image = Image.open(io.BytesIO(image_bytes))
            return np.array(image)
        except Exception as e:
            logger.error(f"Error decoding image: {str(e)}")
            raise

    async def process_auditory(self, audio_data: str) -> Dict[str, Any]:
        """Process auditory input data."""
        # Implement audio processing logic here
        try:
            return {"message": "Audio processing not implemented yet"}
        except Exception as e:
            logger.error(f"Error processing auditory input: {str(e)}")
            raise

    async def process_textual(self, text: str) -> Dict[str, Any]:
        # """Process textual input data."""
        try:
            # word_count = len(text.split())
            # char_count = len(text)
            # sentiment = await self.analyze_sentiment(text)
            # entities = self.extract_entities(text)

            # result = {
            #     "word_count": word_count,
            #     "character_count": char_count,
            #     "sentiment": sentiment,
            #     "entities": entities
            # }

            # logger.info(f"Processed textual input: {result}")
            # return result

            # call openai api here to percieve the text input
            # return the result

            # call LLM api wrapper here
            # logger.info(f"Calling OpenAI API with text: {text}")
            # openai.api_key = os.getenv("OPENAI_API_KEY")
            # result = openai.chat.completions.create(
            #     # api_key=os.getenv("OPENAI_API_KEY"),
            #     model="gpt-4o-mini",
            #     messages=[{"role": "user", "content": f"You are a perception module. You are given a text input and you need to perceive the input. Return the result in a dictionary with the following keys: 'text_analysis', 'sentiment_analysis', 'entity_analysis'. text: {text}"}]
            # ) 
            # return result.choices[0].message.content

            # call gemini api wrapper here
            prompt = f"You are a perception module. You are given a text input and you need to perceive the input. Return the result in a dictionary with the following keys: 'text_analysis', 'sentiment_analysis', 'entity_analysis'. text: {text}"
            result = await gemini_api_wrapper(prompt)
            logger.info(f"Gemini API response: {result}")
            return result

            # #dummy data
            # return {'result': '{\n  "text_analysis": {\n    "length": 43,\n    "word_count": 8,\n    "keywords": ["perception", "layer", "design", "system", "architecture"],\n    "language": "English"\n  },\n  "sentiment_analysis": {\n    "overall_sentiment": "neutral",\n    "emotion": "none",\n    "polarity": 0.0,\n    "subjectivity": 0.0\n  },\n  "entity_analysis": {\n    "entities": [],\n    "topics": ["system architecture", "design"],\n    "absence_of_named_entities": true\n  }\n}', 'interpretation': 'Perceived {\n  "text_analysis": {\n    "length": 43,\n    "word_count": 8,\n    "keywords": ["perception", "layer", "design", "system", "architecture"],\n    "language": "English"\n  },\n  "sentiment_analysis": {\n    "overall_sentiment": "neutral",\n    "emotion": "none",\n    "polarity": 0.0,\n    "subjectivity": 0.0\n  },\n  "entity_analysis": {\n    "entities": [],\n    "topics": ["system architecture", "design"],\n    "absence_of_named_entities": true\n  }\n} in context of {}', 'attention': True}
        except Exception as e:
            logger.error(f"Error processing textual input: {str(e)}")
            raise

    def analyze_colors(self, image_array: np.ndarray) -> Dict[str, Any]:
        """Analyze colors in the image."""
        try:
            average_color = image_array.mean(axis=(0,1)).tolist()
            dominant_color = self.get_dominant_color(image_array)
            return {"average_color": average_color, "dominant_color": dominant_color}
        except Exception as e:
            logger.error(f"Error analyzing colors: {str(e)}")
            raise

    async def detect_objects(self, image_array: np.ndarray) -> List[str]:
        """Detect objects in the image."""
        # Implement object detection logic here
        try:
            return ["object1", "object2", "object3"]
        except Exception as e:
            logger.error(f"Error detecting objects: {str(e)}")
            raise

    @staticmethod
    def extract_text_from_image(image_array: np.ndarray) -> str:
        """Extract text from the image using OCR."""
        try:
            return pytesseract.image_to_string(image_array)
        except Exception as e:
            logger.error(f"Error extracting text from image: {str(e)}")
            raise

    async def analyze_sentiment(self, text: str) -> Dict[str, Any]:
        """Analyze sentiment of the given text."""
        try:
            result = self.sentiment_analyzer(text)[0]
            return {"label": result["label"], "score": result["score"]}
        except Exception as e:
            logger.error(f"Error analyzing sentiment: {str(e)}")
            raise

    def extract_entities(self, text: str) -> List[str]:
        """Extract entities from the given text."""
        # Implement entity extraction logic here
        try:
            return ["entity1", "entity2", "entity3"]
        except Exception as e:
            logger.error(f"Error extracting entities: {str(e)}")
            raise

    def update_memory(self, input_type: str, result: Dict[str, Any]) -> None:
        """Update short-term and long-term memory with processing results."""
        try:
            self.short_term_memory.append({"type": input_type, "result": result})
            if len(self.short_term_memory) > 5:
                self.short_term_memory.pop(0)

            if input_type not in self.long_term_memory:
                self.long_term_memory[input_type] = []
            self.long_term_memory[input_type].append(result)
        except Exception as e:
            logger.error(f"Error updating memory: {str(e)}")
            raise

    def interpret_results(self, result: Dict[str, Any], context: Dict[str, Any]) -> str:
        """Interpret processing results in the given context."""
        # Implement more sophisticated interpretation logic here
        try:
            return f"Perceived {result} in context of {context}"
        except Exception as e:
            logger.error(f"Error interpreting results: {str(e)}")
            raise

    def get_dominant_color(self, image_array: np.ndarray) -> List[int]:
        """Get the dominant color in the image."""
        # Implement dominant color extraction logic here
        try:
            return [128, 128, 128]  # Placeholder return value
        except Exception as e:
            logger.error(f"Error getting dominant color: {str(e)}")
            raise

perception_module = PerceptionModule()

async def handle_perception_task(data: Dict[str, Any]) -> Dict[str, Any]:
    return await perception_module.process(data)