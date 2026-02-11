# Pathology Job Scraper

A Python web scraper built with Playwright to extract email addresses from job postings on:
1. [Pathology Outlines](https://www.pathologyoutlines.com/jobs)
2. [CAP Today](https://captoday-jobs.careerwebsite.com/jobs/)

## Prerequisites

- Python 3.7+
- pip

## Setup

1. **Clone or download this repository.**

2. **Create and activate a virtual environment (recommended):**
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Install Playwright browsers:**
   This is required for the scraper to run the browser automation.
   ```bash
   playwright install chromium
   ```

## Usage

Run the scraper script:

```bash
python scraper.py
```

The script will:
1. Launch a headless browser.
2. Scrape Pathology Outlines (handling potential 503 errors and extracting emails from the main listing).
3. Scrape CAP Today (paginating through all results and visiting each job link).
4. Save the results to `job_emails.csv`.

## Output

The output file `job_emails.csv` will contain the following columns:
- **Source**: The website where the job was found.
- **Job URL**: The link to the specific job posting.
- **Email**: The extracted email address.


