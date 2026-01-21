# app/models.py

import logging
from typing import Dict
from langchain_openai import ChatOpenAI
from langchain_core.language_models import BaseLanguageModel

# Logging setup
logging.basicConfig(level=logging.DEBUG, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class ModelManager:
    """
    A class to centrally manage the LLM models to be used in the application.
    It pre-instantiates models so they can be reused when needed.
    """
    def __init__(self):
        pass
        # self._initialize_models() # [MODIFIED] Removed eager initialization



    def get_model(self, key: str, override_model_name: str = None) -> BaseLanguageModel:
        """
        Returns a NEW model instance corresponding to the specified key.
        Critically, we do NOT cache instances anymore to avoid asyncio Event Loop mismatch errors
        (Future attached to a different loop) when using ThreadPoolExecutor or multiple event loops.
        """
        if override_model_name:
             # Always create fresh instance for override
            return self._create_model_instance(override_model_name)
            
        # For standard keys, map to default model names and create fresh instance
        model_name = "gemini-2.5-flash" # Default fallback
        if key == "fast":
            model_name = "gemini-2.5-flash"
        elif key == "standard":
            model_name = "gemini-2.5-pro"
            
        return self._create_model_instance(model_name)

    def _create_model_instance(self, model_name: str) -> BaseLanguageModel:
        """Helper to create the actual LangChain object"""
        # Lazy import inside method
        from langchain_google_genai import ChatGoogleGenerativeAI
        logger.debug(f"Creating fresh ChatGoogleGenerativeAI instance for: {model_name}")
        return ChatGoogleGenerativeAI(
            model=model_name,
            temperature=0,
            verbose=True
        )

# Create a single model manager instance to be shared across the application
model_manager = ModelManager()
