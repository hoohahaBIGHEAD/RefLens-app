# app/utils/prompt_utils.py

from langchain_core.tools import BaseTool
from typing import List
import json

def render_tools_for_prompt(tools: List[BaseTool]) -> str:
    """
    Renders a list of tools into a markdown-formatted string to be injected into the prompt.
    Escapes all curly braces with double curly braces to prevent template errors.
    
    Args:
        tools: List of BaseTool objects to render.

    Returns:
        A tool description string converted into a format easy for part LLM to understand.
    """
    if not tools:
        return "No tools available."
    
    tool_strings = []
    for tool in tools:
        # Escape all strings
        
        # 1. Escape Args schema
        # Use json.dumps to stringify more reliably and then escape
        args_schema_str = json.dumps(tool.args, indent=2) if tool.args else "{}"
        escaped_args_schema = args_schema_str.replace('{', '{{').replace('}', '}}')

        # 2. Escape description and detailed description
        docstring = tool.description.strip().replace('{', '{{').replace('}', '}}')
        
        description_parts = docstring.split('\n', 1)
        simple_desc = description_parts[0]
        detailed_desc = description_parts[1].strip() if len(description_parts) > 1 else ""

        # Escape all strings end

        tool_str = (
            f"- `name`: `{tool.name}`\n"
            f"  `description`: {simple_desc}\n"
            f"  `args`: `{escaped_args_schema}`"
        )
        if detailed_desc:
            # Use already escaped string for detailed description as well
            tool_str += f"\n  `details`: {detailed_desc}"
            
        tool_strings.append(tool_str)
        
    return "\n".join(tool_strings)