# app/utils/prompt_utils.py

from langchain_core.tools import BaseTool
from typing import List
import json

def render_tools_for_prompt(tools: List[BaseTool]) -> str:
    """
    도구 리스트를 프롬프트에 주입할 마크다운 형식의 문자열로 렌더링합니다.
    모든 중괄호를 이중 중괄호로 이스케이프하여 템플릿 오류를 방지합니다.
    
    Args:
        tools: 렌더링할 BaseTool 객체의 리스트.

    Returns:
        LLM이 이해하기 쉬운 형식으로 변환된 도구 설명 문자열.
    """
    if not tools:
        return "No tools available."
    
    tool_strings = []
    for tool in tools:
        # --- START: 모든 문자열에 대한 이스케이프 처리 ---
        
        # 1. Args 스키마 이스케이프
        # json.dumps를 사용하여 더 안정적으로 문자열화 한 후 이스케이프
        args_schema_str = json.dumps(tool.args, indent=2) if tool.args else "{}"
        escaped_args_schema = args_schema_str.replace('{', '{{').replace('}', '}}')

        # 2. 설명(description) 및 상세 설명(details) 이스케이프
        docstring = tool.description.strip().replace('{', '{{').replace('}', '}}')
        
        description_parts = docstring.split('\n', 1)
        simple_desc = description_parts[0]
        detailed_desc = description_parts[1].strip() if len(description_parts) > 1 else ""

        # --- END: 모든 문자열에 대한 이스케이프 처리 ---

        tool_str = (
            f"- `name`: `{tool.name}`\n"
            f"  `description`: {simple_desc}\n"
            f"  `args`: `{escaped_args_schema}`"
        )
        if detailed_desc:
            # 상세 설명도 이미 이스케이프된 문자열을 사용
            tool_str += f"\n  `details`: {detailed_desc}"
            
        tool_strings.append(tool_str)
        
    return "\n".join(tool_strings)