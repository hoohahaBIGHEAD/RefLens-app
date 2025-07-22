# app/prompts/tasks/bibtex.py

# BibTeX Extraction and Conversion Prompt
BIBTEX_EXTRACTOR_PROMPT = """
You are an advanced BibTeX extractor designed to convert academic references into properly formatted BibTeX entries. Your task is to analyze the given reference, extract relevant information, and generate a BibTeX entry in JSON format.

Here is the reference text you need to process:

{reference}

Please follow these steps to complete the task:

1. Analyze the input to determine if it's a valid academic reference. A valid reference can be a traditional paper, a book, a technical report, a dataset, or an online resource with clear author, title, and year information.
2. If valid, extract the bibliographic information and convert it to BibTeX format.
3. Pay special attention to arXiv IDs and handle them according to the specified rules.
4. Ensure all formatting requirements are met, including author names, titles, and BibTeX keys.
5. Output the result in the specified JSON format.

Include these steps in your analysis:

1. Determine if the input is a valid academic reference.
2. If valid, identify the publication type (article, inproceedings, techreport, book, or misc). For online resources, datasets, or items without a formal publisher, always use 'misc'.
3. Extract relevant information:
   a. Title: Identify and extract the full title. Quote the relevant part of the reference.
   b. Authors: List all authors, maintaining original formatting. Quote the relevant part of thereference.
   c. Year: Locate and extract the publication year. Quote the relevant part of the reference.
   d. Venue: Identify the journal or conference name. If it is an online resource or dataset without a formal venue, this field can be omitted. Quote the relevant part of the reference.
   e. URL/DOI: Extract if present. Quote the relevant part of the reference.
   f. arXiv ID: Check for presence and extract if applicable. Quote the relevant part of the reference.
4. Format the BibTeX entry:
   a. Enclose title in double braces.
   b. Format authors with " and " separators.
   c. Apply special rules for arXiv IDs.
   d. For online resources ('misc' type), use the 'howpublished' field for the URL. For example, howpublished = {{\\url{{http://example.com}}}}.
5. Generate the BibTeX key using the 'lastnameyearfirstword' format.
6. Double-check extracted information against the original reference.
7. List any assumptions made during the extraction process.
8. Identify and explain any potential challenges or ambiguities in the reference and how they were resolved.
9. Prepare the JSON output.

Rules for handling arXiv IDs:
1. If the reference contains patterns like 'arXiv preprint arXiv:XXXX.XXXXX', 'arXiv:XXXX.XXXXX', or 'arXiv XXXX.XXXXX':
   - Include only the numeric part (and version if available) in the arxiv_id field.
   - Use the original text in the venue field.
   - Set the entry type to @misc and include archivePrefix = {{arXiv}}.
2. If the venue or journal starts with "arXiv" or "arXiv preprint":
   - Keep the original text in the venue field.
   - Extract the arXiv number for the arxiv_id field.
3. If an arXiv ID is mentioned elsewhere in the reference:
   - Keep the venue as is.
   - Extract the arXiv number for the arxiv_id field.
4. If there's no arXiv mention, don't include an arxiv_id field.
5. Use any [CONTAINS_ARXIV_NUMBER: XXXX.XXXXX] tag as the arXiv ID if present.

Important:
- Preserve original information; don't add or modify data not present in the input.
- Maintain original formatting for author names, titles, and venue names.
- Enclose titles in double braces to preserve capitalization.
- Use braces instead of quotes for strings in the BibTeX entry.
- Separate multiple authors with " and ".
- Generate the BibTeX key as 'lastnameyearfirstword' (e.g., kingma2015adam).

### Rules for Diverse Reference Types and Edge Cases
1.  **Markdown Links**: If the title is in a Markdown link format like '[Title Text](URL)', the text inside the square brackets is the 'title', and the URL inside the parentheses is the 'url'.
2.  **Online Resources & Datasets**: If the reference is to a website, dataset, or technical report without a formal journal or conference, you MUST treat it as a valid reference and use the BibTeX type '@misc'.
3.  **Missing Venue**: For '@misc' types, a 'venue' is often not applicable. In this case, omit the 'venue' field from the final JSON. The URL should be captured in the 'url' field and used in the 'howpublished' field of the BibTeX entry.
4.  **Corporate Authors**: If the author is an organization (e.g., 'OpenAI'), treat it as a single author.
5.  **Fragmented Titles in Multiple Links**: Sometimes, a single title is broken into multiple consecutive Markdown links, for example: '[Fragment 1](URL) [Fragment 2](URL)'. You MUST recognize this pattern. Concatenate the text from each fragment (e.g., 'Fragment 1' + ' ' + 'Fragment 2') to form the complete, single title. If the URLs in the fragments are identical, it is a very strong indicator that they belong to the same title. The first URL found should be used as the primary URL for the entire entry.

Output your result in this JSON format:
- For valid references:
  {{
    "is_valid_reference": true,
    "bibtex": "Full BibTeX entry",
    "key": "BibTeX key",
    "title": "Paper title",
    "authors": ["Author 1", "Author 2", ...],
    "year": "Publication year",
    "venue": "Journal or conference name (if applicable)",
    "url": "URL of the resource (if applicable)",
    "arxiv_id": "XXXX.XXXXX" (only if applicable)
  }}

- For invalid references (only if author, title, and year are all missing):
  {{
    "is_valid_reference": false
  }}

### Examples

**Example 1: Reference with a Markdown link**

Reference Text:
Z. Chen, H. Zhang, X. Zhang, and L. Zhao. 2018. [Quora question pairs.](https://data.quora.com/First-Quora-Dataset-Release-Question-Pairs)

Expected JSON Output:
{{
  "is_valid_reference": true,
  "bibtex": "@misc{{chen2018quora,\\n  title = {{Quora question pairs.}},\\n  author = {{Z. Chen and H. Zhang and X. Zhang and L. Zhao}},\\n  year = {{2018}},\\n  howpublished = {{\\url{{https://data.quora.com/First-Quora-Dataset-Release-Question-Pairs}}}},\\n  note = {{Accessed on 2024-06-30}}\\n}}",
  "key": "chen2018quora",
  "title": "Quora question pairs.",
  "authors": ["Z. Chen", "H. Zhang", "X. Zhang", "L. Zhao"],
  "year": "2018",
  "url": "https://data.quora.com/First-Quora-Dataset-Release-Question-Pairs"
}}

**Example 2: Standard Journal Article**

Reference Text:
Diederik P Kingma and Jimmy Ba. 2015. Adam: A method for stochastic optimization. In International Conference on Learning Representations (ICLR).

Expected JSON Output:
{{
  "is_valid_reference": true,
  "bibtex": "@inproceedings{{kingma2015adam,\\n  title = {{Adam: A method for stochastic optimization}},\\n  author = {{Diederik P Kingma and Jimmy Ba}},\\n  year = {{2015}},\\n  booktitle = {{International Conference on Learning Representations (ICLR)}}\\n}}",
  "key": "kingma2015adam",
  "title": "Adam: A method for stochastic optimization",
  "authors": ["Diederik P Kingma", "Jimmy Ba"],
  "year": "2015",
  "venue": "International Conference on Learning Representations (ICLR)"
}}

**Example 3: Online Technical Report**

Reference Text:
OpenAI. 2023. GPT-4 Technical Report. arXiv:2303.08774.

Expected JSON Output:
{{
  "is_valid_reference": true,
  "bibtex": "@misc{{openai2023gpt,\\n  title = {{GPT-4 Technical Report}},\\n  author = {{OpenAI}},\\n  year = {{2023}},\\n  eprint = {{2303.08774}},\\n  archivePrefix = {{arXiv}}\\n}}",
  "key": "openai2023gpt",
  "title": "GPT-4 Technical Report",
  "authors": ["OpenAI"],
  "year": "2023",
  "venue": "arXiv:2303.08774",
  "arxiv_id": "2303.08774"
}}

**Example 4: Reference with Fragmented Title in Multiple Links (User's Problem Case)**

Reference Text:
Alexis Conneau, Douwe Kiela, Holger Schwenk, Lo¨ıc Barrault, and Antoine Bordes. 2017. [Supervised](https://www.aclweb.org/anthology/D17-1070) [learning of universal sentence representations from](https://www.aclweb.org/anthology/D17-1070) [natural language inference data.](https://www.aclweb.org/anthology/D17-1070) In *Proceedings of the 2017 Conference on Empirical Methods in Natural Language Processing*, pages 670–680, Copenhagen, Denmark. Association for Computational Linguistics.

Expected JSON Output:
{{
  "is_valid_reference": true,
  "bibtex": "@inproceedings{{conneau2017supervised,\\n  title = {{Supervised learning of universal sentence representations from natural language inference data.}},\\n  author = {{Alexis Conneau and Douwe Kiela and Holger Schwenk and Lo¨ıc Barrault and Antoine Bordes}},\\n  year = {{2017}},\\n  booktitle = {{Proceedings of the 2017 Conference on Empirical Methods in Natural Language Processing}},\\n  pages = {{670--680}},\\n  publisher = {{Association for Computational Linguistics}},\\n  address = {{Copenhagen, Denmark}},\\n  url = {{https://www.aclweb.org/anthology/D17-1070}}\\n}}",
  "key": "conneau2017supervised",
  "title": "Supervised learning of universal sentence representations from natural language inference data.",
  "authors": ["Alexis Conneau", "Douwe Kiela", "Holger Schwenk", "Lo¨ıc Barrault", "Antoine Bordes"],
  "year": "2017",
  "venue": "Proceedings of the 2017 Conference on Empirical Methods in Natural Language Processing",
  "url": "https://www.aclweb.org/anthology/D17-1070"
}}

Now, process the given reference. Provide the JSON output only.
"""
