# app/state.py

from typing import Annotated, Sequence, TypedDict, Optional, List, Any, Dict
from langchain_core.messages import BaseMessage

class AgentState(TypedDict):
    """
    Defines the state of the agent.
    """
    messages: Annotated[Sequence[BaseMessage], lambda x, y: x + y]
    next: str
    sender: str
    current_paper_name: Optional[str]
    files: Optional[List[Any]]
    # --- START: Add state for name mapping ---
    # key: query name, value: canonical name used in the actual file system
    name_mapping: Optional[Dict[str, str]]
    # --- END: Add state for name mapping ---