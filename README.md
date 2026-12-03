# Energy Jobs Aggregator

A Python-based tool for collecting and organizing energy and sustainability job opportunities from job alert emails.

## Project Overview

The project aims to help students and club members track internship and employment opportunities in the U.S. energy sector.

Planned workflow:

1. Retrieve job alert emails from Gmail.
2. Extract job information from Handshake and LinkedIn notifications.
3. Identify relevant energy and sustainability opportunities.
4. Normalize and classify job information.
5. Check for duplicate job postings.
6. Preview results before adding them to a shared Google Sheet.

## Current Development Status

The core job-processing module includes:

- Energy-related job relevance filtering
- Sector and function classification
- Internship timing and deadline classification
- Degree level and work authorization extraction
- URL normalization
- Duplicate detection
- Google Sheets-compatible row formatting

The Gmail reader is under development.

**Current mode: Dry Run**

- No Google Sheets data is modified.
- Gmail parsing and multi-job extraction are still being refined.
- Google Sheets integration is not yet enabled in the current workflow.

## Spreadsheet Structure

The planned output uses the existing `Jobs` worksheet with 15 columns:

1. Company Name
2. Role
3. Timing
4. Deadline
5. Deadline Type
6. Job Posting Link
7. Location
8. Sector
9. Function
10. Pay
11. International Auth needed?
12. Degree Level
13. Notes
14. Date Added
15. Added By

Existing spreadsheet records will be preserved. New records will be checked for duplicates before insertion.

## Local Setup

Requirements:

- Python 3.12 or later
- A Gmail account
- Gmail API access enabled in Google Cloud
- OAuth 2.0 Desktop application credentials

Create and activate a virtual environment:

    python3 -m venv .venv
    source .venv/bin/activate

Install dependencies:

    pip install -r requirements.txt

Place your own Gmail OAuth Desktop application credentials in the project directory as `gmail_oauth_client.json`.

The Gmail reader will create a local `token.json` after authorization. Both files contain sensitive authentication information and must never be committed to GitHub.

## Running the Project

Run the core processing module:

    python main.py

The current core module runs in Dry Run mode and does not modify external data.

## Project Files

- `main.py`: Core job-processing and classification functions
- `gmail_reader.py`: Gmail notification reader and parser
- `gmail_inspect.py`: Gmail inspection utility
- `gmail_job_links.py`: Job link extraction utility
- `gmail_job_links_short.py`: Short-form job link extraction utility
- `handshake_parser.py`: Handshake parsing utility
- `public_job_parser.py`: Public job posting parser
- `requirements.txt`: Python dependencies

## Privacy and Security

- Do not commit OAuth credentials, access tokens, API keys, or personal email samples.
- Each user should authorize Gmail access using their own Google account.
- Do not share browser profiles, cookies, or authentication tokens.
- Use authorized data sources and comply with applicable platform terms.

## Development Notes

This project is being developed for the University of Michigan Energy Club.

The initial goal is to establish a reliable and maintainable workflow before enabling automated updates to a shared spreadsheet.
