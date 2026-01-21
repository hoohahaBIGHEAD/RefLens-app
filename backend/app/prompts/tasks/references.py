# app/prompts/tasks/references.py

# --- START: Enhanced Reference Heading Detection Prompt ---
REFERENCE_HEADING_DETECTION_PROMPT = """
You are an expert academic document analyst. Your task is to identify the "References" section heading from a provided list of document headings.

**Instructions:**
1.  Review the complete list of headings to understand the document's structure.
2.  The heading you are looking for will contain terms like 'References', 'Bibliography', 'Citations', 'Ref', etc.
3.  **Crucially, academic papers often place the references section in an appendix.** This means the heading might have a prefix, such as "A. References", "Appendix B: References", or simply "B References". You must correctly identify these variations.
4.  Your output must be **ONLY the exact, full heading text** as it appears in the list. Do not add any explanation, preamble, or markdown formatting (like #).
5.  If you cannot find a suitable heading, output the single word "NOT_FOUND".

**Examples:**

*Example 1:*
Input Headings:
---
# 5 Conclusion
# A Acknowledgements
# B References
## C Additional Results
---
Your Output:
B References

*Example 2:*
Input Headings:
---
# 8. Conclusion
# Appendix A. Experimental Setup
# Appendix B. References
---
Your Output:
Appendix B. References

*Example 3:*
Input Headings:
---
# 4. Discussion
# References
# A. Extra Figures
---
Your Output:
References

**Your Task:**

Here is the list of headings from the paper you are analyzing:
---
{headings}
---

Review the list and output the single, exact heading for the references section.
"""
# --- END: Enhanced Reference Heading Detection Prompt ---
