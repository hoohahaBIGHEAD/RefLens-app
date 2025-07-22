# app/config.py

import os
from pathlib import Path

# --- Global Path Settings ---
# This file manages all data-related paths to avoid duplication and maintain consistency.

# Set paths based on the project's root directory.
# Since this file (config.py) is in the 'app' directory, use .parent.parent to move to the project root.
BASE_DIR = Path(__file__).parent.parent

# Data directory
DATA_DIR = BASE_DIR / "data"

# Directory where original PDF files are stored (from user upload)
PDF_SOURCE_DIR = DATA_DIR / "uploads"

# Directory where processed markdown files are stored
PROCESSED_MD_DIR = DATA_DIR / "paper"

# --- START: Directory for Crawled Reference PDF Storage ---
# Directory where crawled reference PDFs are managed centrally
CRAWLED_REF_DIR = DATA_DIR / "crawled_references"
# --- END: Directory for Crawled Reference PDF Storage ---


# --- Directory Creation ---
# Automatically creates directories needed at server startup if they don't exist.
PDF_SOURCE_DIR.mkdir(parents=True, exist_ok=True)
PROCESSED_MD_DIR.mkdir(parents=True, exist_ok=True)
# --- START: New Directory Creation Logic ---
CRAWLED_REF_DIR.mkdir(parents=True, exist_ok=True)
# --- END: New Directory Creation Logic ---

# --- User Evaluation Criteria Configuration ---
# Modify this variable to customize importance assessment criteria
USER_EVALUATION_CRITERIA = """As a strict paper reviewer focused on citation verification:
- Prioritize HIGH importance (4-5) for citations with validity issues (Unsubstantiated or Partially substantiated) as these represent potential citation errors that need attention.
- Assign MEDIUM-HIGH importance (3-4) for Method-related citations as they are crucial for reproducibility and verification.
- Assign LOWER importance (1-2) for simple Background information citations unless they contain validity issues.
- Result comparison citations should be MEDIUM importance (3) unless they have validity problems.
- Always flag any citation that doesn't properly support its statement as HIGH importance regardless of category."""

# Alternative examples you can use:
# 
# For LSTM background knowledge focus:
# USER_EVALUATION_CRITERIA = """I lack background knowledge about LSTM. Please assign higher importance to papers that explain LSTM fundamentals well:
# - HIGH importance (4-5) for Method citations that explain LSTM architecture, training, or implementation details.
# - MEDIUM-HIGH importance (3-4) for Background information about LSTM applications and variants.
# - LOWER importance (1-2) for Result comparisons and other citations unless they contain validity issues.
# - Always flag invalid citations (Unsubstantiated) as HIGH importance regardless of topic."""
#
# For citation evaluation focus:
# USER_EVALUATION_CRITERIA = """I am only interested in citation evaluation. Focus on citation validity:
# - Very HIGH importance (5) for Unsubstantiated citations as these are citation errors.
# - HIGH importance (4) for Partially substantiated citations that need review.
# - LOWER importance (1-2) for all other citations regardless of category if they are properly substantiated."""
#
# For methodology focus:
# USER_EVALUATION_CRITERIA = """I am not interested in simple Background information and Results. Focus on methodology:
# - HIGH importance (4-5) for Method-related citations as these are crucial for understanding the approach.
# - LOWER importance (1-2) for Background information and Result comparison citations unless they have validity issues.
# - Always prioritize citation validity issues regardless of category."""

# Default user evaluation criteria
DEFAULT_USER_EVALUATION_CRITERIA = """As a strict paper reviewer focused on citation verification:
- Prioritize HIGH importance (4-5) for citations with validity issues (Unsubstantiated or Partially substantiated) as these represent potential citation errors that need attention.
- Assign MEDIUM-HIGH importance (3-4) for Method-related citations as they are crucial for reproducibility and verification.
- Assign LOWER importance (1-2) for simple Background information citations unless they contain validity issues.
- Result comparison citations should be MEDIUM importance (3) unless they have validity problems.
- Always flag any citation that doesn't properly support its statement as HIGH importance regardless of category."""

# Reference paper analysis settings
REFERENCE_ANALYSIS_CONFIG = {
    "user_level": "Expert",  # Beginner, Intermediate, Expert
    "analysis_focus": "Comprehensive",  # Comprehensive, Methodology, Background, Validation
    "target_audience": "Reviewer",  # Reviewer, Author, Student, Researcher
    "evaluation_criteria": """As an expert reviewer evaluating how referenced papers are utilized:
- Assess the STRATEGIC IMPORTANCE of each referenced paper to the overall research contribution
- Evaluate whether the paper's core contributions are properly understood and utilized
- Identify potential gaps where important aspects of referenced papers are overlooked
- Determine the READING PRIORITY for reviewers who want to thoroughly evaluate this work
- Focus on papers that are CRITICAL for understanding the methodology, validating claims, or assessing novelty
- Provide actionable insights for improving the research quality and citation practices"""
}

# Analysis guide templates per user level
USER_LEVEL_GUIDES = {
    "Beginner": {
        "background_paper": "This paper covers fundamental concepts in the field and helps understand the overall context. Reading the Abstract and Introduction sections will be sufficient.",
        "method_paper": "This paper's methodology is importantly utilized in the original paper. Focus on reading the relevant sections to better understand the core ideas of the original paper.",
        "comparison_paper": "This paper is only mentioned for performance comparison, so you don't need to read it in detail to understand the original paper.",
        "validation_paper": "This paper provides evidence supporting the original paper's claims. Check the relevant results section."
    },
    "Intermediate": {
        "background_paper": "This paper helps understand the development process of the field. It's useful for grasping research motivation and related work.",
        "method_paper": "To understand the methodological contribution of the original paper, you need to clearly identify the differences from this paper. Compare and analyze the algorithm sections.",
        "comparison_paper": "Through comparison with this paper, you can more clearly understand the advantages and limitations of the original paper.",
        "validation_paper": "This is important reference material for understanding experimental design or evaluation methodology. Read it if you're planning reproduction experiments."
    },
    "Expert": {
        "background_paper": "Understanding the core contributions and limitations of this paper allows accurate evaluation of the original paper's novelty.",
        "method_paper": "Verification is needed to determine whether the original paper correctly understood and applied this methodology, and whether there are substantial improvements.",
        "comparison_paper": "Critical review is needed to assess whether fair comparison was conducted and whether the original paper's superiority is actually proven.",
        "validation_paper": "You can determine whether the original paper's claims have sufficient grounds and whether additional verification is needed."
    }
}

# Analysis score criteria
REFERENCE_SCORE_CRITERIA = {
    "background_priority": {
        "description": "Reading priority for understanding Background Information (1-5 points)",
        "criteria": {
            "5": "Essential for understanding the field's context and problem motivation",
            "4": "Important for grasping the research background",
            "3": "Helpful for understanding the broader context",
            "2": "Provides additional background information but is not critical",
            "1": "Minimal background relevance"
        }
    },
    "method_priority": {
        "description": "Reading priority for understanding the Method (1-5 points)",
        "criteria": {
            "5": "Core methodology that must be understood to comprehend the main paper",
            "4": "Significant methodological contribution or tool usage",
            "3": "Related method that enhances understanding",
            "2": "Supplementary methodological information",
            "1": "Minimal methodological relevance"
        }
    },
    "result_comparison_priority": {
        "description": "Reading priority for understanding Result Comparison (1-5 points)",
        "criteria": {
            "5": "Essential baseline or comparison for validating the main paper's claims",
            "4": "Important comparative analysis for understanding performance",
            "3": "Useful comparison for context",
            "2": "Additional comparative information",
            "1": "Trivial or secondary comparison"
        }
    }
}
