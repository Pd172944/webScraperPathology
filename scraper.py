import re
import asyncio
import pandas as pd
from playwright.async_api import async_playwright, TimeoutError as PlaywrightTimeoutError
from bs4 import BeautifulSoup
import time

# --- Helper Functions ---

def extract_emails(text):
    """
    Extracts email addresses from a given text string using regex.
    """
    if not text:
        return []
    # Regex for email extraction (simple but effective for most cases)
    email_pattern = r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'
    emails = re.findall(email_pattern, text)
    # Remove duplicates and return unique emails
    return list(set(emails))

async def safe_goto(page, url, retries=3):
    """
    Navigates to a URL with retries to handle potential network hiccups or 503s.
    """
    for attempt in range(retries):
        try:
            await page.goto(url, wait_until="domcontentloaded", timeout=60000)
            return True
        except Exception as e:
            print(f"Attempt {attempt + 1} failed for {url}: {e}")
            if attempt < retries - 1:
                await asyncio.sleep(5)
    return False

# --- Scraper Logic: Pathology Outlines ---

async def scrape_pathology_outlines(browser):
    """
    Scrapes jobs from Pathology Outlines.
    """
    print("Starting Pathology Outlines scrape...")
    page = await browser.new_page(user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36")
    
    url = "https://www.pathologyoutlines.com/jobs"
    if not await safe_goto(page, url):
        print("Failed to load Pathology Outlines jobs page.")
        await page.close()
        return []

    # Wait for content to load
    try:
        await page.wait_for_selector("body", timeout=10000)
    except:
        pass

    content = await page.content()
    soup = BeautifulSoup(content, 'html.parser')
    
    jobs_data = []
    
    # Pathology Outlines usually lists jobs directly on the page or in sections.
    # We will try to extract emails from the whole page first to see density, 
    # but to be structured, we should look for job containers if possible.
    # Based on standard structure, jobs are often in divs.
    # Let's try to find job blocks. If specific structure isn't clear, we grab all emails 
    # and associate them with the page, but better to try and separate them.
    
    # Heuristic: iterate through potential job container elements
    # Using a generic approach: Look for text blocks containing '@'
    
    # Since the structure might vary, we will scan the main content area.
    # Often contained in #main_content or similar.
    main_content = soup.find(id="main_content") or soup.find("body")
    
    # Strategy: Find all text nodes, if they have an email, treat as a finding.
    # Or better: Iterate over likely job wrappers. 
    # Without live inspection, we'll extract all unique emails found on the page 
    # and if possible, associate with nearby links.
    
    # For this site, jobs are often listed one after another. 
    # We will look for elements that look like job ads.
    
    # Fallback: simple extraction of all emails on the page
    text_content = main_content.get_text(separator="\n")
    emails = extract_emails(text_content)
    
    # Create entries for each email found on the main page
    for email in emails:
        jobs_data.append({
            "Source": "Pathology Outlines",
            "Job URL": url, # Main page as they are often listed there
            "Email": email
        })
        
    print(f"Found {len(jobs_data)} emails on Pathology Outlines main page.")
    await page.close()
    return jobs_data

# --- Scraper Logic: CAP Today ---

async def scrape_cap_today(browser):
    """
    Scrapes jobs from CAP Today.
    """
    print("Starting CAP Today scrape...")
    page = await browser.new_page(user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36")
    
    base_url = "https://captoday-jobs.careerwebsite.com"
    start_url = f"{base_url}/jobs/"
    
    if not await safe_goto(page, start_url):
        print("Failed to load CAP Today jobs page.")
        await page.close()
        return []

    job_links = set()
    
    # Pagination Loop
    while True:
        try:
            # Wait for job list
            await page.wait_for_selector(".job-results-body", timeout=10000)
        except:
            pass # Continue processing what we have

        # Extract job links on current page
        # Links typically contain /job/ and have a numeric ID
        elements = await page.query_selector_all("a[href*='/job/']")
        for el in elements:
            href = await el.get_attribute("href")
            if href:
                # Normalize URL
                full_link = href if href.startswith("http") else base_url + href
                # Simple filter to ensure it's a job detail link (usually has an ID)
                if "/job/" in full_link:
                    job_links.add(full_link)
        
        print(f"Collected {len(job_links)} job links so far...")

        # Check for Next button
        # Usually aria-label="Next" or class="next"
        try:
            next_button = await page.query_selector("a[aria-label='Next']")
            if next_button:
                # Check if disabled
                is_disabled = await next_button.get_attribute("disabled")
                parent_class = await next_button.evaluate("el => el.parentElement.className")
                
                if is_disabled or "disabled" in parent_class:
                    print("Reached last page.")
                    break
                
                await next_button.click()
                await page.wait_for_load_state("networkidle")
                await asyncio.sleep(2) # Polite wait
            else:
                print("No next button found.")
                break
        except Exception as e:
            print(f"Pagination error: {e}")
            break

    print(f"Finished collecting links. Found {len(job_links)} total jobs.")
    
    # Visit each job link
    results = []
    for i, link in enumerate(job_links):
        print(f"Processing {i+1}/{len(job_links)}: {link}")
        try:
            await page.goto(link, wait_until="domcontentloaded", timeout=30000)
            content = await page.content()
            soup = BeautifulSoup(content, 'html.parser')
            text = soup.get_text(separator="\n")
            emails = extract_emails(text)
            
            if emails:
                for email in emails:
                    results.append({
                        "Source": "CAP Today",
                        "Job URL": link,
                        "Email": email
                    })
            else:
                # Add entry even if no email found, to show we checked? 
                # User asked "grab the emails", implies only success.
                # But useful to know which jobs have no email.
                pass 
                
        except Exception as e:
            print(f"Error processing {link}: {e}")
            
        await asyncio.sleep(1) # Polite delay between requests

    await page.close()
    return results

# --- Main Execution ---

async def main():
    async with async_playwright() as p:
        # Launch browser (headless=True is default, but explicit for clarity)
        browser = await p.chromium.launch(headless=True)
        
        # Run scrapers
        po_data = await scrape_pathology_outlines(browser)
        cap_data = await scrape_cap_today(browser)
        
        await browser.close()
        
        # Combine and Save
        all_data = po_data + cap_data
        
        if all_data:
            df = pd.DataFrame(all_data)
            # Clean up: sometimes emails might be scraped incorrectly or generic ones.
            # Removing duplicates
            df.drop_duplicates(subset=['Job URL', 'Email'], inplace=True)
            
            output_file = "job_emails.csv"
            df.to_csv(output_file, index=False)
            print(f"Successfully scraped {len(df)} email records. Saved to {output_file}")
        else:
            print("No emails found.")

if __name__ == "__main__":
    asyncio.run(main())

