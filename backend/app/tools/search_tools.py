
import logging
import requests
import xml.etree.ElementTree as ET
import time
from typing import Optional

logger = logging.getLogger(__name__)

def search_arxiv(query: str) -> Optional[str]:
    """
    Searches ArXiv API for a PDF URL matching the query.
    Prioritizes specific title matches.
    """
    try:
        # 1. Try strict title search first
        encoded_query = requests.utils.quote(f'ti:"{query}"')
        url = f'http://export.arxiv.org/api/query?search_query={encoded_query}&start=0&max_results=3'
        
        logger.debug(f"Querying ArXiv (Title): {url}")
        response = requests.get(url, timeout=10)
        
        if response.status_code == 200:
            root = ET.fromstring(response.content)
            ns = {'atom': 'http://www.w3.org/2005/Atom'}
            entries = root.findall('atom:entry', ns)
            
            for entry in entries:
                title = entry.find('atom:title', ns).text.strip().replace('\n', ' ')
                # Simple verification: matches query somewhat?
                # For now, just take the first result as ArXiv title search is decent.
                # But let's log it.
                logger.info(f"ArXiv Match: '{title}' for query '{query}'")
                
                for link in entry.findall('atom:link', ns):
                    if link.attrib.get('title') == 'pdf':
                        pdf_url = link.attrib.get('href')
                        # Ensure https
                        if pdf_url.startswith("http:"):
                            pdf_url = pdf_url.replace("http:", "https:")
                        # Ensure .pdf (optional, ArXiv links usually don't have it but redirect, but explicit is good)
                        if not pdf_url.endswith(".pdf"):
                            pdf_url += ".pdf"
                        return pdf_url
        else:
            logger.warning(f"ArXiv API returned status {response.status_code}")
            
    except Exception as e:
        logger.error(f"ArXiv search failed for '{query}': {e}")
        
    return None

def search_semanticscholar(query: str) -> Optional[str]:
    """
    Searches Semantic Scholar Graph API for OpenAccess PDF.
    """
    url = "https://api.semanticscholar.org/graph/v1/paper/search"
    params = {
        "query": query,
        "limit": 1,
        "fields": "title,year,openAccessPdf"
    }
    
    try:
        logger.debug(f"Querying S2: {query}")
        response = requests.get(url, params=params, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            if data.get('total', 0) > 0:
                paper = data['data'][0]
                title = paper.get('title')
                pdf_info = paper.get('openAccessPdf')
                
                logger.info(f"S2 Match: '{title}' for query '{query}'")
                
                if pdf_info and pdf_info.get('url'):
                    return pdf_info.get('url')
        elif response.status_code == 429:
            logger.warning("Semantic Scholar API Rate Limit (429). Skipping.")
        else:
            logger.warning(f"S2 API returned status {response.status_code}")
            
    except Exception as e:
        logger.error(f"S2 search failed for '{query}': {e}")
        
    return None

def find_best_pdf_url(query: str) -> Optional[str]:
    """
    Tries multiple APIs to find a PDF URL.
    Order: ArXiv -> Semantic Scholar
    """
    # 1. ArXiv
    url = search_arxiv(query)
    if url:
        return url
        
    # 2. Semantic Scholar (Backoff if needed? No, just try once)
    url = search_semanticscholar(query)
    if url:
        return url
        
    return None
