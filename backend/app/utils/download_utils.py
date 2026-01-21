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

# --- Add crawler settings ---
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
    pattern = r'(?:arxiv:|arXiv:)?(\d{4}\.\d{4,5}(?:v\d+)?)'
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


def download_pdf(url: str, output_path: str, retry_count: int = 3, timeout: int = 60) -> Optional[str]:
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
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
                              'AppleWebKit/537.36 (KHTML, like Gecko) '
                              'Chrome/91.0.4472.124 Safari/537.36'
            }
            with session.get(url, headers=headers, stream=True, timeout=timeout) as response:
                response.raise_for_status()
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
                raise TimeoutError(f"PDF download timed out: {url}")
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


def verify_pdf_content(pdf_path: str, expected_title: str, min_similarity: float = 0.6) -> bool:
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
        logger.info(f"Starting PDF content verification: {pdf_path}")
        try:
            from PyPDF2 import PdfReader
            import re
            try:
                import nltk
                from nltk.tokenize import word_tokenize
                from nltk.corpus import stopwords
                from nltk.metrics.distance import edit_distance
                try:
                    nltk.data.find('tokenizers/punkt')
                except LookupError:
                    logger.info("Downloading NLTK data...")
                    nltk.download('punkt', quiet=True)
                try:
                    nltk.data.find('corpora/stopwords')
                except LookupError:
                    nltk.download('stopwords', quiet=True)
                has_nltk = True
                logger.debug("NLTK library loaded successfully.")
            except ImportError:
                logger.warning("NLTK library is not installed. Using basic similarity check.")
                logger.info("Run 'pip install nltk' to install NLTK.")
                has_nltk = False
                from difflib import SequenceMatcher
            try:
                pdf = PdfReader(pdf_path)
            except Exception as e:
                logger.error(f"Failed to read PDF: {str(e)}")
                return False
            if len(pdf.pages) == 0:
                logger.warning(f"PDF has no pages: {pdf_path}")
                return False
            pages_to_read = min(2, len(pdf.pages))
            all_text = ""
            for i in range(pages_to_read):
                try:
                    page = pdf.pages[i]
                    page_text = page.extract_text()
                    if page_text and len(page_text) > 10:
                        all_text += page_text + "\n"
                except Exception as e:
                    logger.warning(f"Failed to extract text from page {i+1}: {str(e)}")
            if not all_text or len(all_text) < 10:
                logger.warning(f"Could not extract text from PDF: {pdf_path}")
                return False
            expected_clean = re.sub(r'[^\w\s]', ' ', expected_title).lower().strip()
            expected_clean = ' '.join(expected_clean.split())
            text_clean = re.sub(r'[^\w\s]', ' ', all_text).lower().strip()
            text_clean = ' '.join(text_clean.split())
            if has_nltk:
                stop_words = set(stopwords.words('english'))
                expected_tokens = word_tokenize(expected_clean)
                expected_tokens = [w for w in expected_tokens if w not in stop_words and len(w) > 1]
                text_tokens = word_tokenize(text_clean)
                best_similarity = 0
                check_tokens = text_tokens[:min(500, len(text_tokens))]
                words_found = 0
                total_important_words = len(expected_tokens)
                if total_important_words > 0:
                    for token in expected_tokens:
                        for text_token in check_tokens:
                            max_edit_distance = max(1, len(token) // 3)
                            if token == text_token or (len(token) > 3 and edit_distance(token, text_token) <= max_edit_distance):
                                words_found += 1
                                break
                    word_match_ratio = words_found / total_important_words
                    logger.debug(f"Important word match ratio: {word_match_ratio:.4f} ({words_found}/{total_important_words})")
                    expected_ngrams = set()
                    for n in range(2, min(4, len(expected_tokens) + 1)):
                        for i in range(len(expected_tokens) - n + 1):
                            expected_ngrams.add(' '.join(expected_tokens[i:i+n]))
                    text_window_size = min(200, len(text_tokens))
                    text_ngrams = set()
                    for n in range(2, min(4, text_window_size + 1)):
                        for i in range(text_window_size - n + 1):
                            text_ngrams.add(' '.join(text_tokens[i:i+n]))
                    common_ngrams = expected_ngrams.intersection(text_ngrams)
                    ngram_ratio = len(common_ngrams) / len(expected_ngrams) if expected_ngrams else 0
                    logger.debug(f"N-gram match ratio: {ngram_ratio:.4f}")
                    best_similarity = 0.7 * word_match_ratio + 0.3 * ngram_ratio
                else:
                    best_similarity = 0.5
            else:
                best_similarity = SequenceMatcher(None, expected_clean, text_clean[:1000]).ratio()
                lines = all_text.split('\n')
                first_few_lines = ' '.join(lines[:min(10, len(lines))])
                first_few_lines_clean = re.sub(r'[^\w\s]', ' ', first_few_lines).lower().strip()
                first_few_lines_clean = ' '.join(first_few_lines_clean.split())
                first_lines_similarity = SequenceMatcher(None, expected_clean, first_few_lines_clean).ratio()
                best_similarity = max(best_similarity, first_lines_similarity)
            logger.info(f"PDF title similarity: {best_similarity:.4f}, Threshold: {min_similarity}")
            logger.debug(f"Expected title: '{expected_title}'")
            adjusted_threshold = min(min_similarity, 0.4)
            return best_similarity >= adjusted_threshold
        except ImportError as e:
            logger.warning(f"Required libraries are not installed: {str(e)}")
            logger.info("Run 'pip install PyPDF2 nltk' to install the required libraries.")
            return True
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
        driver = webdriver.Chrome(
            service=ChromeService(ChromeDriverManager().install()),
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
    pdf_links = []
    try:
        logger.debug(f"Starting PDF link search: '{paper_title}'")
        pdf_buttons = driver.find_elements(By.XPATH, "//div[contains(@class, 'gs_or_ggsm')]/a[contains(@href, '.pdf')]")
        for button in pdf_buttons:
            href = button.get_attribute('href')
            if href and href.strip():
                if "researchgate.net" in href.lower():
                    pdf_links.append(href)
                else:
                    pdf_links.insert(0, href)
                    logger.info(f"Found PDF button link: {href}")
        if not pdf_links:
            logger.debug("Could not find direct PDF links, searching for paper repository links")
            repository_links = []
            priority_sites = ['arxiv.org', 'ieeexplore.ieee.org', 'dl.acm.org', 'sciencedirect.com',
                              'springer.com', 'nature.com', 'acs.org', 'wiley.com']
            title_links = driver.find_elements(By.XPATH, "//h3[contains(@class, 'gs_rt')]/a")
            for link in title_links:
                href = link.get_attribute('href')
                text = link.text.strip()
                if not href or not text:
                    continue
                similarity = SequenceMatcher(None, text.lower(), paper_title.lower()).ratio()
                if similarity >= 0.7:
                    is_priority = any(site in href.lower() for site in priority_sites)
                    if is_priority:
                        repository_links.insert(0, href)
                        logger.info(f"Found high-priority repository link (Similarity: {similarity:.2f}): {href}")
                    else:
                        repository_links.append(href)
                        logger.info(f"Found paper repository link (Similarity: {similarity:.2f}): {href}")
            if repository_links:
                first_repo = repository_links[0]
                logger.info(f"Attempting to access repository link: {first_repo}")
                try:
                    driver.set_page_load_timeout(30)
                    driver.get(first_repo)
                    time.sleep(3)
                except TimeoutException:
                    logger.warning("Repository page load timed out. Stopping load and continuing.")
                    driver.execute_script("window.stop();")
                if "arxiv.org" in first_repo:
                    try:
                        arxiv_pdf_link = driver.find_element(By.XPATH, "//a[contains(@href, '/pdf/') and contains(@href, '.pdf')]")
                        href = arxiv_pdf_link.get_attribute('href')
                        if href:
                            pdf_links.append(href)
                            logger.info(f"Found arXiv PDF link: {href}")
                    except NoSuchElementException:
                        logger.warning("Could not find PDF link on arXiv page.")
                elif "ieeexplore.ieee.org" in first_repo:
                    try:
                        download_buttons = driver.find_elements(By.XPATH,
                            "//a[contains(@class, 'pdf-btn') or contains(@class, 'download') or contains(@aria-label, 'PDF')]")
                        for button in download_buttons:
                            href = button.get_attribute('href')
                            if href and '.pdf' in href.lower():
                                pdf_links.append(href)
                                logger.info(f"Found IEEE PDF link: {href}")
                                break
                    except Exception as e:
                        logger.warning(f"Failed to find PDF link on IEEE page: {str(e)}")
                try:
                    pdf_candidates = driver.find_elements(By.XPATH,
                        "//a[contains(@href, '.pdf') or contains(translate(., 'PDF', 'pdf'), 'pdf') or " +
                        "contains(@class, 'pdf') or contains(@id, 'pdf') or " +
                        "contains(@aria-label, 'PDF') or contains(@title, 'PDF')]")
                    for candidate in pdf_candidates:
                        href = candidate.get_attribute('href')
                        if href and href.strip():
                            pdf_links.append(href)
                            logger.info(f"Found PDF link on repository page: {href}")
                            break
                except Exception as e:
                    logger.warning(f"Failed to find PDF link on repository page: {str(e)}")
        if not pdf_links:
            logger.debug("Could not find PDF in repository links, searching citation/version info")
            cite_links = driver.find_elements(By.XPATH, "//a[contains(@class, 'gs_or_cit') or contains(@href, 'citation')]")
            version_links = driver.find_elements(By.XPATH, "//a[contains(text(), 'version') or contains(text(), 'Version')]")
            if version_links:
                try:
                    logger.info("Attempting to access other versions of the paper")
                    version_links[0].click()
                    time.sleep(2)
                    version_pdf_buttons = driver.find_elements(By.XPATH, "//div[contains(@class, 'gs_or_ggsm')]/a[contains(@href, '.pdf')]")
                    for button in version_pdf_buttons:
                        href = button.get_attribute('href')
                        if href and href.strip():
                            pdf_links.append(href)
                            logger.info(f"Found PDF link on other versions page: {href}")
                            break
                    driver.back()
                    time.sleep(1)
                except Exception as e:
                    logger.warning(f"Error accessing other versions page: {str(e)}")
                    try:
                        driver.back()
                    except:
                        pass
            if not pdf_links and cite_links:
                try:
                    logger.info("Attempting to access citation info page")
                    cite_links[0].click()
                    time.sleep(2)
                    bibtex_text = driver.find_element(By.TAG_NAME, "pre").text
                    arxiv_id = extract_arxiv_eprint(bibtex_text)
                    if arxiv_id:
                        pdf_links.append(f"https://arxiv.org/pdf/{arxiv_id}.pdf")
                        logger.info(f"Found arXiv ID from citation info: {arxiv_id}")
                    driver.back()
                    time.sleep(1)
                except Exception as e:
                    logger.warning(f"Error accessing citation info page: {str(e)}")
                    try:
                        driver.back()
                    except:
                        pass
        if pdf_links:
            logger.info(f"Found a total of {len(pdf_links)} PDF links.")
        else:
            logger.warning("Could not find any PDF links.")
        return pdf_links
    except Exception as e:
        logger.error(f"An error occurred during PDF link search: {str(e)}")
        return pdf_links

def create_search_query(bibtex_entry: Dict[str, Any], use_quotes: bool = True) -> str:
    try:
        title = bibtex_entry.get("title", "")
        if not title:
            logger.warning("Cannot create search query: title is missing")
            return ""
        authors = bibtex_entry.get("authors", [])
        author_str = bibtex_entry.get("author", "")
        year = bibtex_entry.get("year", "")
        arxiv_id = bibtex_entry.get("arxiv_id", "")
        if arxiv_id and re.match(r'\d{4}\.\d{4,5}(?:v\d+)?$', arxiv_id):
            logger.info(f"Found arXiv ID: {arxiv_id}, using as direct query")
            return f"arXiv:{arxiv_id}"
        first_author = ""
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
        stopwords = {'a', 'an', 'the', 'in', 'on', 'at', 'of', 'for', 'and', 'or',
                     'to', 'with', 'by', 'as', 'is', 'are', 'was', 'were', 'be',
                     'been', 'being', 'have', 'has', 'had', 'do', 'does', 'did',
                     'but', 'if', 'then', 'else', 'when', 'up', 'down', 'from'}
        clean_title = re.sub(r'[^\w\s]', ' ', title)
        title_words = [word for word in clean_title.lower().split() if word not in stopwords and len(word) > 2]
        if len(title_words) > 5:
            title_words = title_words[:5]
        if use_quotes:
            query = f'"{title}"'
        else:
            query = title
        if first_author and year:
            query = f"{query} author:{first_author} {year}"
        elif first_author:
            query = f"{query} author:{first_author}"
        elif year:
            query = f"{query} {year}"
        logger.info(f"Generated search query: '{query}'")
        return query
    except Exception as e:
        logger.error(f"Error creating search query: {str(e)}")
        title = bibtex_entry.get("title", "")
        return f'"{title}"' if title and use_quotes else title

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
    # Extract only the title part from the search query (for PDF content verification and link search)
    title_match = re.match(r'^(.*?)\s\(', search_query)
    title = title_match.group(1).strip() if title_match else search_query

    if not title:
        logger.warning("Cannot extract title from search query, skipping download.")
        return None

    # Sanitize the entire search query for use as the filename
    safe_filename = sanitize_filename_for_os(search_query)
    pdf_path = os.path.join(pdf_base_path, f"{safe_filename}.pdf")

    # --- START: Prioritize direct ArXiv download ---
    # Check if the search query contains an ArXiv ID (e.g., "arXiv:2303.08774")
    arxiv_id = extract_arxiv_eprint(search_query)
    if arxiv_id:
        logger.info(f"Detected ArXiv ID in search query: {arxiv_id}. Prioritizing direct download.")
        direct_download_path = download_arxiv_direct(arxiv_id, pdf_path)
        if direct_download_path and os.path.exists(direct_download_path):
            logger.info(f"Direct ArXiv download successful: {direct_download_path}")
            return direct_download_path
        logger.warning(f"Direct ArXiv download failed for ID {arxiv_id}. Falling back to Google Scholar search.")
    # --- END: Prioritize direct ArXiv download ---

    # 2. Re-check if the file exists (also checked in the Agent, but added here for function's robustness)
    if os.path.exists(pdf_path):
        logger.info(f"File '{safe_filename}' already exists (checked at function level).")
        if verify_pdf_content(pdf_path, title):
            logger.info(f"Existing file content verification successful: {pdf_path}")
            return pdf_path
        else:
            logger.warning(f"Existing file content verification failed, attempting to re-download: {pdf_path}")
            invalid_pdf_path = pdf_path + ".invalid"
            try:
                os.rename(pdf_path, invalid_pdf_path)
                logger.info(f"Renamed invalid PDF file: {invalid_pdf_path}")
            except Exception as e:
                logger.error(f"Failed to rename invalid PDF file: {str(e)}")

    # 3. Execute Google Scholar search
    return _search_and_download_scholar(driver, search_query, pdf_path, title)


def _search_and_download_scholar(driver: webdriver.Chrome, search_query: str, pdf_path: str, title: str) -> Optional[str]:
    """
    Helper function to perform search and download from Google Scholar.
    """
    logger.info(f"Starting search on Google Scholar: {search_query}")
    base_url = "https://scholar.google.com/scholar?q="
    # For the first attempt, search with the full query in double quotes for accuracy
    query_url = base_url + quote(f'"{search_query}"')
    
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

        # Find PDF links
        pdf_links = find_pdf_links(driver, title)

        # If no links are found on the first search, re-search with a broader query (without quotes)
        if not pdf_links:
            logger.warning(f"Could not find PDF with exact search. Retrying with a general search.")
            query_url = base_url + quote(search_query) # Retry without quotes
            driver.get(query_url)
            time.sleep(2)
            wait_for_search_results(driver)
            pdf_links = find_pdf_links(driver, title)

        if not pdf_links:
            logger.warning(f"Could not find PDF links for '{search_query}'.")
            return None

        # Filter out ResearchGate links
        filtered_links = [link for link in pdf_links if "researchgate.net" not in link.lower()]
        if not filtered_links:
            logger.warning(f"Could not find valid PDF links (excluding ResearchGate) for '{title}'.")
            return None
        
        pdf_link = filtered_links[0].strip()
        logger.info(f"Selected PDF link to download: {pdf_link}")
        
        # Execute download
        download_result = download_pdf(pdf_link, pdf_path, retry_count=2, timeout=60)
        
        if download_result and os.path.exists(download_result):
            # Verify the downloaded file
            if verify_pdf_content(download_result, title):
                logger.info(f"PDF content verification successful: {download_result}")
                return download_result
            else:
                logger.warning(f"PDF content verification failed. The wrong paper may have been downloaded: {download_result}")
                invalid_pdf_path = download_result + ".invalid"
                try:
                    os.rename(download_result, invalid_pdf_path)
                    logger.info(f"Renamed invalid PDF file: {invalid_pdf_path}")
                except Exception as e:
                    logger.error(f"Failed to rename invalid PDF file: {str(e)}")
                return None
        else:
            logger.error(f"Ultimately failed to download PDF: {pdf_link}")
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

# --- START: Modify the return value of the save_reference_failed_file function ---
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
            title_encoded = title.replace(" ", "+")
            scholar_link = f"https://scholar.google.com/scholar?q={title_encoded}"
            content += f"- **Manual Search**: [Search on Google Scholar]({scholar_link})\n"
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
# --- END: Modify the return value of the save_reference_failed_file function ---
