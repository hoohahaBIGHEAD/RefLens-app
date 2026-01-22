# app/utils/download_utils.py

import os
import re
import time
import logging
from pathlib import Path
from typing import Optional, Tuple
from urllib.parse import urlparse, unquote
import threading
from typing import List, Dict, Any
import requests
from difflib import SequenceMatcher
from urllib.parse import quote

# Import unified name matching logic
from app.utils.name_matching_utils import normalize_text, find_best_nltk_match, ensure_nltk_resources

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service as ChromeService
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, WebDriverException, NoSuchElementException
from webdriver_manager.chrome import ChromeDriverManager

# Import the magic module (for file type verification)
try:
    import magic
except ImportError:
    logging.warning("python-magic module not found. File type validation will be disabled.")
    magic = None

logger = logging.getLogger("utils.download_utils")

# Crawler settings
CRAWLER_USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
CRAWLER_TIMEOUT = 30
CRAWLER_RETRY_COUNT = 2

def sanitize_filename_for_os(filename: str) -> str:
    logger.debug(f"Before sanitizing filename: {filename}")
    invalid_chars = ['\\', '/', ':', '*', '?', '"', '<', '>', '|']
    for char in invalid_chars:
        filename = filename.replace(char, ' ')
    filename = filename.replace('&', 'and')
    filename = ' '.join(filename.split())
    if len(filename) > 255:
        filename = filename[:252] + "..."
    logger.debug(f"After sanitizing filename: {filename}")
    return filename


def sanitize_pdf_link(pdf_url: str) -> str:
    if 'arxiv.org/abs/' in pdf_url:
        pdf_url = pdf_url.replace('/abs/', '/pdf/') + '.pdf'
    if pdf_url.endswith('#'):
        pdf_url = pdf_url[:-1]
    end_patterns = ['&download=true', '&type=pdf', '?download=true']
    for pattern in end_patterns:
        if pdf_url.endswith(pattern):
            pdf_url = pdf_url[:-len(pattern)]
    return pdf_url


def extract_arxiv_eprint(text: str) -> Optional[str]:
    # Matches:
    # arxiv:1804.09541
    # arXiv:1804.09541
    # 1804.09541
    # abs/1804.09541
    pattern = r'(?:arxiv:|arXiv:|abs/)?(\d{4}\.\d{4,5}(?:v\d+)?)'
    match = re.search(pattern, text)
    if match:
        return match.group(1)
    return None


def ensure_directory_exists(directory_path: str) -> bool:
    try:
        if not directory_path:
            logger.error("Directory path is empty.")
            return False
        logger.debug(f"Checking/creating directory: {directory_path}")
        if os.path.exists(directory_path):
            if os.path.isdir(directory_path):
                logger.debug(f"Directory already exists: {directory_path}")
                return True
            else:
                logger.error(f"Path exists but is not a directory: {directory_path}")
                return False
        os.makedirs(directory_path, exist_ok=True)
        logger.info(f"Directory created: {directory_path}")
        return True
    except Exception as e:
        logger.error(f"Error creating directory: {str(e)}")
        return False


def download_pdf(url: str, output_path: str, retry_count: int = 3, timeout: int = 60, cookies: Optional[List[Dict]] = None, user_agent: Optional[str] = None) -> Optional[str]:
    """
    Downloads a PDF file from a URL.
    
    The save path (output_path) should match the format specified in state.py (e.g., 
    "./papers_pdf/{paper_name}.pdf" or "./papers_pdf/{reference_name}/{reference_name}.pdf").
    If the extension is not ".pdf", it will be added automatically.
    
    Args:
        url: The PDF URL to download.
        output_path: The file path to save to.
        retry_count: The number of retry attempts.
        timeout: The request timeout in seconds.
        cookies: Optional list of cookies from Selenium (dict format).
        user_agent: Optional User-Agent string.
        
    Returns:
        Optional[str]: The path to the downloaded PDF, or None on failure.
    """
    logger.debug(f"Starting PDF download - URL: {url}, Output path: {output_path}")
    
    # URL validation
    parsed_url = urlparse(url)
    if not parsed_url.scheme or not parsed_url.netloc:
        logger.error(f"Invalid URL: {url}")
        return None

    # Add .pdf extension if it's missing from the output path (to match the format from state)
    if not output_path.lower().endswith('.pdf'):
        output_path += '.pdf'

    # Check the output directory (the path is created according to the folder structure defined in state.py)
    output_dir = str(Path(output_path).parent)
    if not ensure_directory_exists(output_dir):
        logger.error(f"Could not create output directory: {output_dir}")
        return None

    if not output_path:
        logger.error("Output file path is empty.")
        return None

    # Retry logic
    for attempt in range(retry_count):
        try:
            logger.info(f"Attempting to download PDF {attempt+1}/{retry_count}: {url}")
            session = requests.Session()
            
            # Apply cookies (Sync from Selenium)
            if cookies:
                for cookie in cookies:
                    session.cookies.set(cookie['name'], cookie['value'])
            
            headers = {
                'User-Agent': user_agent or 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
                              'AppleWebKit/537.36 (KHTML, like Gecko) '
                              'Chrome/91.0.4472.124 Safari/537.36',
                # Emulate Referer to look like it came from Google Scholar
                'Referer': 'https://scholar.google.com/'
            }
            with session.get(url, headers=headers, stream=True, timeout=timeout) as response:
                try:
                    response.raise_for_status()
                except requests.exceptions.HTTPError as e:
                    status_code = response.status_code
                    logger.error(f"HTTP Error {status_code} downloading {url}: {e}")
                    raise e

                content_type = response.headers.get('Content-Type', '')
                if 'application/pdf' not in content_type and not url.lower().endswith('.pdf'):
                    logger.warning(f"Response may not be a PDF: {content_type}")
                with open(output_path, 'wb') as f:
                    for chunk in response.iter_content(chunk_size=8192):
                        if chunk:
                            f.write(chunk)
                logger.info(f"PDF downloaded successfully: {output_path}")
                return output_path
        except requests.exceptions.Timeout:
            logger.warning(f"Download timed out (attempt {attempt+1}/{retry_count}): {url}")
            if attempt == retry_count - 1:
                logger.error(f"Final timeout error for: {url}")
        except requests.exceptions.HTTPError:
            # Already logged above, just pass to continue/retry loop or break if strictly fatal
            time.sleep(2)
        except requests.exceptions.RequestException as e:
            logger.warning(f"Error during download (attempt {attempt+1}/{retry_count}): {str(e)}")
            time.sleep(2)
    logger.error(f"Failed to download PDF (all attempts): {url}")
    return None


def download_arxiv_direct(arxiv_id: str, target_path: str, timeout: int = 60) -> Optional[str]:
    logger.debug(f"Starting direct arXiv download - ID: {arxiv_id}, Target path: {target_path}")
    base_arxiv_id = re.sub(r'v\d+$', '', arxiv_id)
    output_dir = os.path.dirname(target_path)
    if not ensure_directory_exists(output_dir):
        logger.error(f"Could not create output directory: {output_dir}")
        return None
    arxiv_url = f"https://arxiv.org/pdf/{arxiv_id}.pdf"
    try:
        logger.info(f"Attempting to download PDF from arXiv: {arxiv_url}")
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }
        with requests.get(arxiv_url, headers=headers, stream=True, timeout=timeout) as response:
            response.raise_for_status()
            with open(target_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)
            logger.info(f"arXiv PDF downloaded successfully: {target_path}")
            return target_path
    except requests.exceptions.RequestException as e:
        logger.error(f"Error during arXiv download: {str(e)}")
        return None


def cleanup_empty_directory(directory_path: str) -> bool:
    try:
        if not os.path.exists(directory_path) or not os.path.isdir(directory_path):
            logger.warning(f"Directory does not exist: {directory_path}")
            return False
        files = os.listdir(directory_path)
        non_hidden_files = [f for f in files if not f.startswith('.')]
        if len(non_hidden_files) == 0:
            for f in files:
                if f.startswith('.'):
                    file_path = os.path.join(directory_path, f)
                    try:
                        os.remove(file_path)
                        logger.debug(f"Removed hidden file: {file_path}")
                    except Exception as e:
                        logger.warning(f"Failed to remove hidden file: {file_path}, Error: {str(e)}")
            os.rmdir(directory_path)
            logger.info(f"Removed empty directory: {directory_path}")
            return True
        return False
    except Exception as e:
        logger.error(f"An error occurred during directory cleanup: {str(e)}")
        return False


def verify_pdf_content(pdf_path: str, expected_title: str, expected_authors: List[str] = [], min_similarity: float = 0.7) -> bool:
    try:
        if not pdf_path or not expected_title:
            logger.error("PDF path or expected title is empty.")
            return False
        if not os.path.exists(pdf_path) or not os.path.isfile(pdf_path):
            logger.error(f"PDF file does not exist: {pdf_path}")
            return False
        file_size = os.path.getsize(pdf_path)
        if file_size < 10 * 1024:
            logger.warning(f"PDF file is too small ({file_size} bytes). It might be invalid.")
            return False
        logger.info(f"Starting PDF content verification: {pdf_path} (Expected: '{expected_title}')")

        try:
            from PyPDF2 import PdfReader
            import re
            
            # Ensure NLTK resources are available
            ensure_nltk_resources()
            
            from difflib import SequenceMatcher

            try:
                pdf = PdfReader(pdf_path)
            except Exception as e:
                logger.error(f"Failed to read PDF: {str(e)}")
                return False
            
            if len(pdf.pages) == 0:
                logger.warning(f"PDF has no pages: {pdf_path}")
                return False
            
            # Extract text from first few pages
            pages_to_read = min(3, len(pdf.pages))
            all_text = ""
            for i in range(pages_to_read):
                try:
                    page = pdf.pages[i]
                    page_text = page.extract_text()
                    if page_text:
                        all_text += page_text + "\n"
                except Exception as e:
                    logger.warning(f"Failed to extract text from page {i+1}: {str(e)}")
            
            if not all_text or len(all_text) < 50:
                # Scanned PDF Detection: If file > 50KB but no text, it's likely scanned.
                if file_size > 50 * 1024:
                    logger.warning(f"File size {file_size} bytes but extracted text is minimal (<50 chars). Assuming Scanned PDF.")
                    return True # Soft pass for scanned PDFs
                else:
                    logger.warning(f"Could not extract sufficient text from PDF and file is small: {pdf_path}")
                    return False
            
            # --- PPT / Slide Detection ---
            # Check for common academic paper sections. 
            all_text_lower = all_text.lower()
            validation_keywords = ["abstract", "introduction", "references", "bibliography", "related work"]
            found_keywords = [1 for kw in validation_keywords if kw in all_text_lower]
            keyword_score = sum(found_keywords)
            
            if keyword_score < 1 and len(pdf.pages) < 15: # Short doc without sections -> Suspicious (PPT?)
                # Check file size again. PPT export to PDF might be weird.
                logger.warning("PDF lacks common academic keywords and is short. Likely a PPT/Slide.")
                return False

            # --- Similarity Check ---
            # Use unified normalization logic
            expected_normalized = normalize_text(expected_title)
            # Check header area (~3000 chars)
            text_prefix_normalized = normalize_text(all_text[:3000])

            # Use SequenceMatcher for title
            # Check if expected title is IN the text (substring match)
            if expected_normalized in text_prefix_normalized:
                title_similarity = 1.0
            else:
                title_similarity = SequenceMatcher(None, expected_normalized, text_prefix_normalized).ratio()

                # Also check pure substring presence of significant words
                expected_words = [w for w in expected_clean.split() if len(w) > 3]
                found_words = [w for w in expected_words if w in text_prefix]
                if expected_words:
                    word_overlap = len(found_words) / len(expected_words)
                    title_similarity = max(title_similarity, word_overlap)

            logger.info(f"Title Similarity: {title_similarity:.2f} (Threshold: {min_similarity})")
            
            # --- Author Check ---
            author_valid = True
            if expected_authors:
                cleaned_text = all_text.lower()
                found_some_author = False
                for author in expected_authors:
                    # Normalize: "Doe, John" -> "doe" (Last name check is most robust)
                    # "John Doe" -> "doe"
                    # "J. Doe" -> "doe"
                    parts = re.split(r'[\s,.]+', author.lower())
                    parts = [p for p in parts if len(p) > 2] # Skip initials
                    
                    # If any substantial name part is found, give credit
                    # But ideally we want the Last Name. 
                    # Heuristic: Check all parts, if any match, it's a good sign.
                    for part in parts:
                        if part in cleaned_text:
                            found_some_author = True
                            break
                    if found_some_author: break
                
                if not found_some_author:
                    logger.warning(f"Author verification failed. None of {expected_authors} found in text.")
                    author_valid = False
                else:
                    logger.info("Author verification passed.")

            # Decision Logic
            # If title is very high (>0.85), allow author fail (OCR issues?) -> No, user wants strictness.
            # Enforce Both.
            
            # Lower title threshold slightly if Abstract is PRESNT (Strong paper signal)
            effective_threshold = min_similarity
            if keyword_score >= 2: 
                effective_threshold -= 0.1 # Allow 0.6 if it definitely looks like a paper
            
            if title_similarity >= effective_threshold and author_valid:
                return True
            else:
                logger.warning(f"Verification failed. Title Score: {title_similarity:.2f}/{effective_threshold}, Author Valid: {author_valid}")
                return False

        except Exception as e:
            logger.error(f"Internal error during PDF content verification: {str(e)}")
            return False
    except Exception as e:
        logger.error(f"Unexpected error during PDF verification: {str(e)}")
        return False


def log_download_results(paper_dir: str, downloaded_papers: list, failed_papers: list) -> Tuple[str, str]:
    """
    Logs the download results to a file.
    Previously, it simply logged to "download_list.log", but now it uses a filename
    based on the base folder name of paper_dir to reflect the structure in state.py.
    
    Args:
        paper_dir: The paper directory path (e.g., individual paper folder under pdf_base_path).
        downloaded_papers: A list of successfully downloaded papers.
        failed_papers: A list of failed paper downloads.
        
    Returns:
        Tuple[str, str]: The path to the success log file, and the path to the failure log file.
    """
    import datetime
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    
    # Generate log filenames using the basename of the paper folder, according to the structure in state.py.
    paper_name = os.path.basename(os.path.normpath(paper_dir))
    success_log_path = os.path.join(paper_dir, f"{paper_name}_download_list.log")
    failed_log_path = os.path.join(paper_dir, f"{paper_name}_download_failed_list.log")
    
    logger.debug(f"Checking log file directory: {paper_dir}")
    if not os.path.exists(paper_dir):
        try:
            os.makedirs(paper_dir, exist_ok=True)
            logger.info(f"Created log file directory: {paper_dir}")
        except Exception as e:
            logger.error(f"Failed to create log file directory: {str(e)}")
            return "", ""
    
    try:
        temp_success_path = f"{success_log_path}.tmp"
        with open(temp_success_path, "w", encoding="utf-8") as f:
            f.write(f"# Download list of reference papers ({timestamp})\n\n")
            if downloaded_papers:
                for i, paper in enumerate(downloaded_papers, 1):
                    title = paper.get("title", "Untitled")
                    path = paper.get("path", "")
                    f.write(f"[{i}] {title} ({path})\n")
            else:
                f.write("No papers were downloaded.\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp_success_path, success_log_path)
        logger.info(f"Successfully wrote download success log file: {success_log_path}")
    except Exception as e:
        logger.error(f"Failed to write download success log file: {str(e)}")
        if os.path.exists(temp_success_path):
            try:
                os.remove(temp_success_path)
            except:
                pass
    
    try:
        temp_failed_path = f"{failed_log_path}.tmp"
        with open(temp_failed_path, "w", encoding="utf-8") as f:
            f.write(f"# List of failed reference paper downloads ({timestamp})\n\n")
            if failed_papers:
                for i, paper in enumerate(failed_papers, 1):
                    title = paper.get("title", "Untitled")
                    error = paper.get("error", "Unknown error")
                    f.write(f"[{i}] {title} ({error})\n")
            else:
                f.write("No papers failed to download.\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp_failed_path, failed_log_path)
        logger.info(f"Successfully wrote download failure log file: {failed_log_path}")
    except Exception as e:
        logger.error(f"Failed to write download failure log file: {str(e)}")
        if os.path.exists(temp_failed_path):
            try:
                os.remove(temp_failed_path)
            except:
                pass
    
    logger.info(f"Download results have been logged: \n  - Success log: {success_log_path}\n  - Failure log: {failed_log_path}")
    return success_log_path, failed_log_path


def setup_driver(
    use_remote_debug: bool = False,
    remote_debug_port: int = 9222,
    user_agent: Optional[str] = None,
    headless: bool = False
) -> webdriver.Chrome:
    options = Options()

    if use_remote_debug:
        logger.info("Connecting to an existing Chrome session.")
        options.debugger_address = f"127.0.0.1:{remote_debug_port}"
    else:
        logger.info("Starting a new Chrome session.")

    if headless:
        options.add_argument("--headless=new")

    options.add_argument("--window-size=1920,1080")
    options.add_argument("--disable-gpu")
    options.add_argument("--disable-extensions")
    options.add_argument("--disable-popup-blocking")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_argument("--disable-notifications")
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option("useAutomationExtension", False)

    if user_agent:
        options.add_argument(f"--user-agent={user_agent}")
    else:
        options.add_argument(f"--user-agent={CRAWLER_USER_AGENT}")

    try:
        driver_path = os.getenv("CHROMEDRIVER_PATH")
        if driver_path and os.path.exists(driver_path):
            logger.info(f"Using configured ChromeDriver: {driver_path}")
            service = ChromeService(executable_path=driver_path)
        else:
            logger.info("Using WebDriver Manager to install ChromeDriver...")
            service = ChromeService(ChromeDriverManager().install())

        driver = webdriver.Chrome(
            service=service,
            options=options
        )
        driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
        driver.execute_cdp_cmd('Network.setUserAgentOverride', {"userAgent": user_agent or CRAWLER_USER_AGENT})
        driver.maximize_window()
        driver.set_page_load_timeout(CRAWLER_TIMEOUT)
        return driver
    except Exception as e:
        logger.error(f"Error setting up Chrome WebDriver: {str(e)}")
        raise


def beep_alert():
    try:
        if os.name == 'posix':
            os.system("osascript -e 'beep 3'")
        elif os.name == 'nt':
            import winsound
            for _ in range(3):
                winsound.Beep(1000, 500)
    except Exception as e:
        logger.error(f"Error playing alert sound: {str(e)}")


def check_captcha(driver: webdriver.Chrome) -> bool:
    try:
        page_html = driver.page_source.lower()
        captcha_indicators = [
            "User needs to confirm they are not a robot",
            "i'm not a robot",
            "captcha",
            "recaptcha",
            "robot check",
            "security check"
        ]
        for indicator in captcha_indicators:
            if indicator in page_html:
                return True
        try:
            captcha_frames = driver.find_elements(By.CSS_SELECTOR, "iframe[title*='reCAPTCHA']")
            if captcha_frames:
                return True
        except:
            pass
        return False
    except Exception as e:
        logger.error(f"Error checking for CAPTCHA: {str(e)}")
        return False


def async_captcha_wait(driver: webdriver.Chrome, callback=None):
    global _CAPTCHA_FLAG
    _CAPTCHA_FLAG = True
    def run():
        beep_count = 0
        while True:
            if not _CAPTCHA_FLAG:
                return
            try:
                if not check_captcha(driver):
                    logger.info("CAPTCHA has been resolved.")
                    break
                if beep_count % 10 == 0:
                    beep_alert()
                    logger.warning("Waiting for CAPTCHA... User input required.")
                beep_count += 1
                time.sleep(3)
            except Exception as e:
                logger.error(f"Error during CAPTCHA monitoring: {str(e)}")
                return
        if callback and _CAPTCHA_FLAG:
            try:
                callback()
            except Exception as e:
                logger.error(f"Error executing callback after CAPTCHA resolution: {str(e)}")
    t = threading.Thread(target=run, daemon=True)
    t.start()


def stop_captcha_monitor():
    global _CAPTCHA_FLAG
    _CAPTCHA_FLAG = False
    logger.info("CAPTCHA monitoring has been stopped.")


def wait_for_search_results(driver: webdriver.Chrome, timeout: int = 10) -> bool:
    try:
        WebDriverWait(driver, timeout).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, 'div.gs_r'))
        )
        return True
    except TimeoutException:
        logger.warning(f"Search results loading timeout ({timeout}s)")
        return False
    except Exception as e:
        logger.error(f"Error confirming search results loading: {str(e)}")
        return False


def find_pdf_links(driver: webdriver.Chrome, paper_title: str) -> List[str]:
    """
    Simplified version: Only looks for direct PDF links on the Google Scholar results page.
    Does NOT navigate to repository pages or check other versions/citations.
    """
    pdf_links = []
    try:
        logger.debug(f"Starting PDF link search (Simple Mode): '{paper_title}'")
        
        # Look for ANY link in the source column (right side), not just those ending in .pdf
        # The class 'gs_or_ggsm' contains the [PDF] or [HTML] link
        source_links = driver.find_elements(By.XPATH, "//div[contains(@class, 'gs_or_ggsm')]/a")
        
        for link in source_links:
            href = link.get_attribute('href')
            text = link.text.upper()
            
            if href and href.strip():
                # Check if it looks like a PDF link
                is_pdf = False
                
                # 1. Standard extension check
                if '.pdf' in href.lower():
                    is_pdf = True
                # 2. ArXiv / ACL style check (e.g., arxiv.org/pdf/1234.5678)
                elif '/pdf/' in href.lower():
                    is_pdf = True
                # 3. Explicit text label check
                elif 'PDF' in text:
                    is_pdf = True
                    
                if is_pdf:
                    if "researchgate.net" in href.lower():
                        # ResearchGate links often require login or have captchas
                        pdf_links.append(href)
                    else:
                        pdf_links.insert(0, href)
                        logger.info(f"Found PDF link: {href} (Source: {text})")
        
        if pdf_links:
            logger.info(f"Found a total of {len(pdf_links)} direct PDF links.")
        else:
            logger.warning("Could not find any direct PDF links on the search results page.")
            
        return pdf_links

    except Exception as e:
        logger.error(f"An error occurred during simple PDF link search: {str(e)}")
        return pdf_links

def _handle_invalid_file(file_path: str) -> None:
    """
    Moves an invalid file to a 'invalid' subdirectory instead of just renaming it.
    """
    try:
        if not os.path.exists(file_path):
            return
            
        parent_dir = os.path.dirname(file_path)
        invalid_dir = os.path.join(parent_dir, "invalid")
        ensure_directory_exists(invalid_dir)
        
        file_name = os.path.basename(file_path)
        target_path = os.path.join(invalid_dir, file_name)
        
        # If target exists, overwrite or append timestamp (simplify to overwrite for now)
        if os.path.exists(target_path):
            os.remove(target_path)
            
        os.rename(file_path, target_path)
        logger.info(f"Moved invalid file to: {target_path}")
    except Exception as e:
        logger.error(f"Failed to move invalid file: {str(e)}")


def create_search_query(bibtex_entry: Dict[str, Any], use_quotes: bool = False) -> str:
    """
    Generates a search query in the format: "Paper Title Author Year" (without quotes)
    This fuzzy matching is often more robust than exact quoted searches.
    """
    try:
        title = bibtex_entry.get("title", "")
        if not title:
            logger.warning("Cannot create search query: title is missing")
            return ""
            
        # ArXiv ID check
        arxiv_id = bibtex_entry.get("arxiv_id", "")
        if arxiv_id and re.match(r'\d{4}\.\d{4,5}(?:v\d+)?$', arxiv_id):
            logger.info(f"Found arXiv ID: {arxiv_id}, using as direct query")
            return f"arXiv:{arxiv_id}"

        authors = bibtex_entry.get("authors", [])
        author_str = bibtex_entry.get("author", "")
        year = bibtex_entry.get("year", "")
        
        first_author = ""
        # Extract first author logic
        if authors:
            if isinstance(authors, list) and len(authors) > 0:
                first_author_full = authors[0]
                if "," in first_author_full:
                    first_author = first_author_full.split(",")[0].strip()
                else:
                    parts = first_author_full.split()
                    if parts:
                        first_author = parts[-1].strip()
            elif isinstance(authors, str):
                parts = authors.split("and")
                if parts:
                    first_author_part = parts[0].strip()
                    if "," in first_author_part:
                        first_author = first_author_part.split(",")[0].strip()
                    else:
                        words = first_author_part.split()
                        if words:
                            first_author = words[-1].strip()
        
        if not first_author and author_str:
             if isinstance(author_str, str):
                parts = author_str.split("and")
                if parts:
                    first_author_part = parts[0].strip()
                    if "," in first_author_part:
                        first_author = first_author_part.split(",")[0].strip()
                    else:
                        words = first_author_part.split()
                        if words:
                            first_author = words[-1].strip()

        # Construct simple query: Title + First Author + Year
        query_parts = [title]
        if first_author:
            query_parts.append(first_author)
        if year:
            query_parts.append(str(year))
            
        query = " ".join(query_parts)
        
        # Remove special characters that might confuse search
        query = query.replace('"', '').replace("'", "")
        
        logger.info(f"Generated search query: '{query}'")
        return query
    except Exception as e:
        logger.error(f"Error creating search query: {str(e)}")
        return bibtex_entry.get("title", "")

def build_paper_filename(bibtex_entry: Dict[str, Any]) -> str:
    title = bibtex_entry.get("title", "Untitled Paper")
    authors = bibtex_entry.get("authors", "")
    first_author = "Unknown"
    if authors:
        if isinstance(authors, list) and len(authors) > 0:
            first_author = authors[0].split()[-1]
        elif isinstance(authors, str):
            parts = authors.split("and")
            if parts:
                first_author = parts[0].strip().split()[-1]
    year = bibtex_entry.get("year", "")
    identifier = bibtex_entry.get("identifier", "") or bibtex_entry.get("eprint", "")
    if identifier:
        filename = f"{title} ({first_author} {year} {identifier})"
    elif year:
        filename = f"{title} ({first_author} {year})"
    else:
        filename = f"{title} ({first_author})"
    safe_filename = sanitize_filename_for_os(filename)
    return safe_filename

def crawl_paper(search_query: str, driver: webdriver.Chrome, pdf_base_path: str) -> Optional[str]:
    """
    Searches for a paper on Google Scholar using the given search_query and downloads the PDF.

    Args:
        search_query (str): The search query, in the format 'Paper Title (Year Author)'.
        driver (webdriver.Chrome): The Selenium WebDriver instance.
        pdf_base_path (str): The base path to save downloaded PDFs.

    Returns:
        Optional[str]: The path to the successfully downloaded file, or None on failure.
    """
    # 1. Prepare title and filename
    # Extract Title and Authors from search query
    # Format: "Title (Year Author)" or just "Title"
    title = search_query
    authors = []
    
    match = re.match(r'^(.*?)\s\((\d{4})\s?(.*)\)', search_query)
    if match:
        title = match.group(1).strip()
        author_str = match.group(3).strip()
        if author_str:
             if "," in author_str:
                 authors = [a.strip() for a in author_str.split(",")]
             elif "and" in author_str:
                 authors = [a.strip() for a in author_str.split("and")]
             else:
                 authors = [author_str] # Single author or space separated list treated as one for now
    else:
        # Fallback regex if year is missing or format differs
        match_simple = re.match(r'^(.*?)\s\((.*?)\)', search_query)
        if match_simple:
            title = match_simple.group(1).strip()
            # Try to guess authors from the parens part
            potential_authors = match_simple.group(2).strip()
            if not re.match(r'^\d{4}$', potential_authors): # If not just a year
                 authors = [potential_authors]

    if not title:
        logger.warning("Cannot extract title from search query, skipping download.")
        return None
        
    logger.info(f"Extracted for verification - Title: '{title}', Authors: {authors}")

    # Sanitize the entire search query for use as the filename
    safe_filename = sanitize_filename_for_os(search_query)
    pdf_path = os.path.join(pdf_base_path, f"{safe_filename}.pdf")

    # Prioritize direct ArXiv download
    # Check if the search query contains an ArXiv ID (e.g., "arXiv:2303.08774")
    arxiv_id = extract_arxiv_eprint(search_query)
    if arxiv_id:
        logger.info(f"Detected ArXiv ID in search query: {arxiv_id}. Prioritizing direct download.")
        direct_download_path = download_arxiv_direct(arxiv_id, pdf_path)
        if direct_download_path and os.path.exists(direct_download_path):
            logger.info(f"Direct ArXiv download successful: {direct_download_path}")
            # Verify content just to log title mismatch if any (for user awareness)
            if not verify_pdf_content(direct_download_path, title, expected_authors=[]):
                 logger.warning(f"ArXiv ID {arxiv_id} matched, but Title/Author verification failed. "
                                f"Likely title update by author. Keeping file as ArXiv ID is authoritative.")
            
            return direct_download_path
        logger.warning(f"Direct ArXiv download failed for ID {arxiv_id}. Falling back to Google Scholar search.")


    # 2. Re-check if the file exists using fuzzy matching
    # Instead of checking only strict filename, check if any file in the directory matches the name
    existing_files = [f for f in os.listdir(pdf_base_path) if f.lower().endswith('.pdf')]
    
    # Try exact match first (fastest)
    if safe_filename + ".pdf" in existing_files:
        best_match_path = pdf_path
    else:
        # Use NLTK based fuzzy match
        best_match_name = find_best_nltk_match(safe_filename, existing_files)
        best_match_path = os.path.join(pdf_base_path, best_match_name) if best_match_name else None

    if best_match_path and os.path.exists(best_match_path):
        logger.info(f"Existing file found via match: '{best_match_path}' (Original query: '{search_query}')")
        # For existing files, be strict.
        if verify_pdf_content(best_match_path, title, expected_authors=authors):
            logger.info(f"Existing file content verification successful: {best_match_path}")
            return best_match_path
        else:
            logger.warning(f"Existing file content verification failed for match: {best_match_path}. Attempting to re-download.")
            # If the fuzzy matched file is WRONG, move it to invalid??
            # Be careful: Fuzzy match might have picked a WRONG paper.
            # Only invalidate if we are sure it was SUPPOSED to be this paper.
            # But here `find_best_nltk_match` gives us the "best candidate". If verification fails, 
            # it might just be a different paper that matched loosely. 
            # So, DO NOT invalidate blindly. Just proceed to download new copy.
            pass

    # 3. Execute Google Scholar search
    return _search_and_download_scholar(driver, search_query, pdf_path, title, authors)


def _search_and_download_scholar(driver: webdriver.Chrome, search_query: str, pdf_path: str, title: str, authors: List[str] = []) -> Optional[str]:
    """
    Helper function to perform search and download from Google Scholar.
    """
    logger.info(f"Starting search on Google Scholar: {search_query}")
    base_url = "https://scholar.google.com/scholar?q="
    # Use the search query directly (it's already optimized for fuzzy matching: Title Author Year)
    query_url = base_url + quote(search_query)
    
    try:
        try:
            driver.set_page_load_timeout(30)
            driver.get(query_url)
            time.sleep(2)
        except TimeoutException:
            logger.warning("Page load timed out. Stopping load and continuing.")
            driver.execute_script("window.stop();")

        # CAPTCHA detection and handling
        captcha_retry_count = 0
        max_captcha_retries = 2
        while check_captcha(driver) and captcha_retry_count < max_captcha_retries:
            captcha_retry_count += 1
            logger.warning(f"CAPTCHA detected (attempt {captcha_retry_count}/{max_captcha_retries}). Waiting for user input...")
            beep_alert()
            
            captcha_wait_start = time.time()
            max_captcha_wait_seconds = 60
            
            # Wait for CAPTCHA to be resolved
            while check_captcha(driver):
                time.sleep(2)
                if time.time() - captcha_wait_start > max_captcha_wait_seconds:
                    logger.error(f"CAPTCHA wait time ({max_captcha_wait_seconds}s) exceeded. Skipping this item.")
                    return None
            
            logger.info("CAPTCHA appears to be resolved. Continuing.")

        # Helper to attempt download from a list of links
        def try_download_from_list(links):
            for link in links:
                if "researchgate.net" in link.lower():
                    continue
                logger.info(f"Selected PDF link to download: {link}")
                
                 # Capture cookies and User-Agent from Selenium session
                selenium_cookies = driver.get_cookies()
                selenium_ua = driver.execute_script("return navigator.userAgent;")
                
                result = download_pdf(
                    link, 
                    pdf_path, 
                    retry_count=2, 
                    timeout=60, 
                    cookies=selenium_cookies, 
                    user_agent=selenium_ua
                )
                if result and os.path.exists(result):
                    if verify_pdf_content(result, title, expected_authors=authors):
                        logger.info(f"PDF content verification successful: {result}")
                        return result
                    else:
                        logger.warning(f"PDF content verification failed for: {result}")
                        _handle_invalid_file(result)
            return None

        # 1. First attempt with initial links
        pdf_links = find_pdf_links(driver, title)
        success_path = try_download_from_list(pdf_links)
        if success_path:
            return success_path
            
        logger.info(f"Initial download attempt failed (Links found: {len(pdf_links)}). Attempting to find hidden versions...")

        # 2. If failed, expand "All versions" / "Show all results"
        try:
            # 1. "All versions" link (e.g. "All 6 versions") - usually 'a.gs_nph'
            all_versions_links = driver.find_elements(By.CSS_SELECTOR, "a.gs_nph")
            
            # 2. "Show all results" link (at the bottom when top result is citation)
            show_all_links = driver.find_elements(By.CSS_SELECTOR, "div#gs_res_ccl_bot a")
            
            potential_links = all_versions_links + show_all_links
            
            target_link = None
            for link in potential_links:
                txt = link.text.lower()
                if ("versions" in txt or "버전" in txt or  # 'Version' (Korean)
                    "results" in txt or "결과" in txt or  # 'Results' (Korean)
                    "show" in txt or "표시" in txt or    # 'Show' (Korean)
                    "see" in txt):
                    target_link = link
                    break
            
            if target_link:
                logger.info(f"Hidden link detected: '{target_link.text}'. Clicking it...")
                driver.execute_script("arguments[0].scrollIntoView(true);", target_link)
                time.sleep(0.5)
                target_link.click()
                time.sleep(3) # Wait for page reload
                
                # Re-scan for PDF links on the new page
                new_pdf_links = find_pdf_links(driver, title)
                logger.info(f"Found {len(new_pdf_links)} links after expanding results.")
                
                success_path = try_download_from_list(new_pdf_links)
                if success_path:
                    return success_path
            else:
                logger.warning("No 'All versions' or 'Show all results' link found.")

        except Exception as e:
             logger.warning(f"Error trying to click 'All versions'/'Show all results': {e}")
             
        # Final check for Citation only to warn user
        if not pdf_links:
             try:
                first_result = driver.find_element(By.CSS_SELECTOR, "div.gs_r")
                if "[CITATION]" in first_result.text.upper() or "[인용]" in first_result.text:  # '[Citation]' (Korean)
                   logger.warning(f"Result for '{title}' likely a CITATION ONLY entry (No direct link).")
                else:
                   logger.warning(f"Could not find PDF links for '{search_query}'.")
             except:
                pass

        logger.error(f"Ultimately failed to download PDF for: {title}")
        return None

    except TimeoutException as e:
        logger.error(f"Page load timeout error occurred: {e}")
        return None
    except WebDriverException as e:
        logger.error(f"WebDriver error occurred: {e}")
        return None
    except Exception as e:
        logger.error(f"An unexpected error occurred during paper crawling: {e}", exc_info=True)
        return None
    finally:
        # If there is an async CAPTCHA monitor, stop it here
        try:
            stop_captcha_monitor()
        except NameError: # If stop_captcha_monitor is not defined
            pass


def save_reference_failed_file(failed_papers: List[Dict], md_base_path: str, paper_id: str) -> Optional[str]:
    """
    Saves the list of failed crawls to a markdown file and returns the file path on success.
    """
    if not failed_papers or not md_base_path or not paper_id:
        return None
    try:
        # Since paper_id might already be sanitized, use it directly for path construction
        output_dir = os.path.join(md_base_path, paper_id)
        ensure_directory_exists(output_dir)
        
        file_path = os.path.join(output_dir, f"{paper_id}_references_failed.md")
        temp_file_path = f"{file_path}.tmp"

        content = f"# List of Failed Paper Crawls\n\n"
        content += f"This document provides information on the {len(failed_papers)} paper(s) that failed to be crawled among the references of the '{paper_id}' paper.\n\n"
        for i, paper in enumerate(failed_papers, 1):
            title = paper.get("title", "Untitled")
            error = paper.get("error", "Unknown error")
            content += f"## {i}. {title}\n\n"
            content += f"- **Reason for failure**: {error}\n"
            
            # Use the optimized search query logic if available
            try:
                search_query = create_search_query(paper)
                if not search_query: 
                    search_query = title
            except:
                search_query = title
                
            query_encoded = quote(search_query)
            scholar_link = f"https://scholar.google.com/scholar?q={query_encoded}"
            # Use HTML for target="_blank"
            content += f"- **Manual Search**: <a href='{scholar_link}' target='_blank'>Search on Google Scholar</a>\n"
            content += "\n---\n\n"
        
        with open(temp_file_path, "w", encoding="utf-8") as f:
            f.write(content)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp_file_path, file_path)
        
        logger.info(f"Successfully saved file with information on failed paper crawls: {file_path}")
        # Return the path (str) of the created file instead of a boolean
        return file_path
    except Exception as e:
        logger.error(f"An error occurred while saving the list of failed references: {str(e)}")
        return None

