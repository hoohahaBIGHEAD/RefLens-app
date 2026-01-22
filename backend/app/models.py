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
        self.models: Dict[str, BaseLanguageModel] = {}
        # self._initialize_models() # [MODIFIED] Removed eager initialization

    def _create_model(self, key: str) -> BaseLanguageModel:
        """
        Lazily creates the model instance.
        """
        logger.info(f"Lazily initializing model: {key}...")
        
        # Gemini Configuration
        try:
            from langchain_google_genai import ChatGoogleGenerativeAI
            
            if key == "fast":
                return ChatGoogleGenerativeAI(
                    model="gemini-2.5-flash",
                    temperature=0,
                    verbose=True
                )
            elif key == "standard":
                return ChatGoogleGenerativeAI(
                    model="gemini-2.5-pro",
                    temperature=0,
                    verbose=True
                )
            else:
                raise ValueError(f"Unknown model key: {key}")
                
        except ImportError:
            logger.error("langchain-google-genai is not installed.")
            raise

    def get_model(self, key: str, override_model_name: str = None) -> BaseLanguageModel:
        """
        Returns the model instance corresponding to the specified key.
        If override_model_name is provided, it tries to get/create that specific model directly.
        """
        if override_model_name:
            # [FIX] Do NOT cache models to avoid "Future attached to a different loop" error.
            # Always create a fresh client instance bound to the current event loop.
            
            # Resolve aliases if passed as override
            real_model_name = override_model_name
            if override_model_name == "fast":
                real_model_name = "gemini-2.5-flash"
            elif override_model_name == "standard":
                real_model_name = "gemini-2.5-pro"
                
            logger.debug(f"Creating fresh model instance for override: {override_model_name} -> {real_model_name}")
            from langchain_google_genai import ChatGoogleGenerativeAI
            return ChatGoogleGenerativeAI(
                model=real_model_name,
                temperature=0,
                verbose=True
            )

        # [FIX] Do not use self.models cache
        return self._create_model(key)

# Create a single model manager instance to be shared across the application
model_manager = ModelManager()
