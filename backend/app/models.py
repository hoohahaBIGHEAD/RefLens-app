# app/models.py

import logging
from typing import Dict
from langchain_openai import ChatOpenAI
from langchain_core.language_models import BaseLanguageModel

# Logging setup
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class ModelManager:
    """
    A class to centrally manage the LLM models to be used in the application.
    It pre-instantiates models so they can be reused when needed.
    """
    def __init__(self):
        self.models: Dict[str, BaseLanguageModel] = {}
        self._initialize_models()

    def _initialize_models(self):
        """
        Initializes predefined models.
        """
        logger.info("Initializing models...")

        try:
            from langchain_anthropic import ChatAnthropic
            # # Lightweight model for fast tasks
            # self.models["fast"] = ChatAnthropic(
            #     model="claude-3-haiku-20240307",
            #     temperature=0,
            #     verbose=False
            # )
            self.models["fast"] = ChatOpenAI(
                model="gpt-4o-mini",
                temperature=0,
                verbose=False
            )
            # # Standard model for tasks requiring high accuracy
            # self.models["standard"] = ChatAnthropic(
            #     model="claude-3-haiku-20240307",
            #     # model="claude-3-7-sonnet-20250219",
            #     temperature=0,
            #     verbose=False
            # )
            self.models["standard"] = ChatOpenAI(
                model="gpt-4o",
                temperature=0,
                verbose=False
            )
            # --- START: Modification for enhanced stability ---
            # This code is executed only if the langchain-anthropic library is installed.
        except ImportError:
            logger.warning("langchain-anthropic is not installed. Skipping Claude model ('standard').")
            logger.warning("To use the Claude model, run 'uv pip install langchain-anthropic'.")
            # --- END: Modification for enhanced stability ---

        logger.info(f"Models initialized successfully: {list(self.models.keys())}")

    def get_model(self, key: str) -> BaseLanguageModel:
        """
        Returns the model instance corresponding to the specified key.

        Args:
            key (str): The key of the model to retrieve ('fast', 'standard', etc.).

        Returns:
            BaseLanguageModel: The requested model instance.
        
        Raises:
            ValueError: If no model corresponding to the requested key is found.
        """
        model = self.models.get(key)
        if model is None:
            raise ValueError(f"Model with key '{key}' not found.")
        return model

# Create a single model manager instance to be shared across the application
model_manager = ModelManager()
