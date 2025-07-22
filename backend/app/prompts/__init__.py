# app/prompts/__init__.py

# 각 에이전트의 시스템 프롬프트 불러오기
from .agents.sentence_verification import SENTENCE_VERIFICATION_PROMPT

# 각 작업별 프롬프트 불러오기
from .tasks.toc import TOC_EXTRACTION_PROMPT, TOC_DEPTH_ADJUSTMENT_PROMPT
from .tasks.references import REFERENCE_HEADING_DETECTION_PROMPT
from .tasks.bibtex import BIBTEX_EXTRACTOR_PROMPT