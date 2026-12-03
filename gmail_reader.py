import os
import base64
import re
from datetime import datetime
from html.parser import HTMLParser
from urllib.parse import urlsplit, urlunsplit

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]

JOB_FIELDS = [
    "Company Name", "Role", "Timing", "Deadline", "Deadline Type",
    "Job Posting Link", "Location", "Sector", "Function", "Pay",
    "International Auth needed?", "Degree Level", "Notes",
    "Date Added", "Added By"
]

def get_gmail_service():
    creds = Credentials.from_authorized_user_file("token.json", SCOPES) if os.path.exists("token.json") else None
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
    if not creds or not creds.valid:
        flow = InstalledAppFlow.from_client_secrets_file("gmail_oauth_client.json", SCOPES)
        creds = flow.run_local_server(port=0, access_type="offline", prompt="consent")
    with open("token.json", "w") as f:
        f.write(creds.to_json())
    return build("gmail", "v1", credentials=creds)

def decode_content(data):
    if not data:
        return ""
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding).decode("utf-8", errors="ignore")

class EmailHTMLParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.text_parts = []
        self.links = []
        self.current_link = None
        self.skip_depth = 0

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag in ("script", "style"):
            self.skip_depth += 1
        if tag == "a":
            self.current_link = {"text": "", "url": attrs.get("href", "")}
        if tag == "img" and attrs.get("alt"):
            self.text_parts.append(attrs["alt"])

    def handle_data(self, data):
        if self.skip_depth:
            return
        text = re.sub(r"\s+", " ", data).strip()
        if text:
            self.text_parts.append(text)
            if self.current_link is not None:
                self.current_link["text"] += text + " "

    def handle_endtag(self, tag):
        if tag in ("script", "style") and self.skip_depth:
            self.skip_depth -= 1
        if tag == "a" and self.current_link is not None:
            self.current_link["text"] = self.current_link["text"].strip()
            if self.current_link["url"]:
                self.links.append(self.current_link)
            self.current_link = None

def extract_email_content(payload):
    plain_parts, html_parts, links = [], [], []

    def walk(part):
        mime_type = part.get("mimeType", "")
        data = part.get("body", {}).get("data")
        if data:
            content = decode_content(data)
            if mime_type == "text/plain":
                plain_parts.append(content)
            elif mime_type == "text/html":
                parser = EmailHTMLParser()
                parser.feed(content)
                html_parts.append("\n".join(parser.text_parts))
                links.extend(parser.links)
        for subpart in part.get("parts", []):
            walk(subpart)

    walk(payload)
    body = "\n".join(plain_parts).strip() or "\n".join(html_parts).strip()
    body = re.sub(r"\n{3,}", "\n\n", body)
    return body, links

def clean_lines(body):
    return [re.sub(r"\s+", " ", line).strip() for line in body.splitlines() if line.strip()]

def get_source(sender):
    sender = sender.lower()
    if "handshake" in sender or "joinhandshake.com" in sender:
        return "Handshake"
    if "linkedin" in sender:
        return "LinkedIn"
    return "Other"

def is_relevant_job_link(link):
    text = link["text"].lower()
    url = link["url"].lower()
    excluded = ("unsubscribe", "preferences", "privacy", "notification settings")
    return not any(word in text or word in url for word in excluded)

def select_job_link(links):
    links = [link for link in links if is_relevant_job_link(link)]
    priorities = [
        ("view job", "view job"),
        ("apply now", "apply now"),
        ("apply", "apply")
    ]

    for label, _ in priorities:
        for link in links:
            if link["text"].strip().lower() == label:
                return link["url"]

    for link in links:
        text = link["text"].lower()
        if any(word in text for word in ("internship", "intern", "analyst", "associate", "manager", "engineer")):
            return link["url"]

    return ""

def extract_company(lines, subject):
    for line in lines:
        match = re.search(r"(?:a new role at|new job at)\s+(.+?)\s+(?:matches|is|was)", line, re.I)
        if match:
            return match.group(1).strip(" .")

    if subject:
        match = re.search(r"(?:job|role|opportunity)\s+(?:at|with)\s+(.+)", subject, re.I)
        if match:
            return match.group(1).strip()

    return ""

def extract_role(lines, company):
    company_index = next(
        (i for i, line in enumerate(lines) if company and line.lower() == company.lower()),
        -1
    )

    if company_index >= 0:
        for line in lines[company_index + 1:company_index + 4]:
            if re.search(r"\b(intern|internship|co-op|analyst|associate|consultant|manager|specialist|engineer)\b", line, re.I):
                return clean_role(line, company)

    for line in lines:
        if re.search(r"\b(intern|internship|co-op|analyst|associate|consultant|manager|specialist|engineer)\b", line, re.I):
            return clean_role(line, company)

    return ""

def clean_role(line, company):
    role = re.sub(r"\$[\d,.]+\s*(?:-|–|—|to)\s*\$?[\d,.]+.*$", "", line, flags=re.I).strip()
    role = re.split(r"\s*[•|]\s*", role)[0].strip()
    if company and role.lower().startswith(company.lower()):
        role = role[len(company):].strip(" :-|")
    return role

def extract_pay(lines):
    pattern = r"\$\s?[\d,]+(?:\.\d{1,2})?\s*(?:(?:-|–|—|to)\s*\$?\s?[\d,]+(?:\.\d{1,2})?)?(?:\s*/\s*(?:hr|hour|year|yr)|\s+per\s+(?:hour|year))?"
    for line in lines:
        match = re.search(pattern, line, re.I)
        if match:
            return match.group(0).strip()
    return ""

def extract_location(lines):
    for line in lines:
        if "•" not in line:
            continue
        parts = [part.strip() for part in line.split("•")]
        for part in parts:
            if "," in part and not re.search(r"\$|internship|co-op", part, re.I):
                location = re.sub(r"\s*\([^)]*\)", "", part).strip()
                if len(location) < 100:
                    return location
    return ""

def extract_timing(text):
    text = text.lower()
    summer = bool(re.search(r"\bsummer\b", text))
    academic = bool(re.search(r"\b(winter|fall|spring)\b", text))

    if summer and academic:
        return "Both"
    if summer:
        return "Summer"
    if academic:
        return "In-Semester"
    return "Verify"

def extract_degree(text):
    text = text.lower()
    if "bachelor" in text or "undergraduate" in text:
        return "Bachelor's"
    if "master" in text or "graduate student" in text:
        return "Master's"
    if "ph.d" in text or "phd" in text or "doctoral" in text:
        return "PhD"
    if "all degree levels" in text or "any degree" in text:
        return "Any"
    return "Verify"

def extract_auth(text):
    text = text.lower()
    no_sponsorship = (
        "will not sponsor" in text or
        "unable to sponsor" in text or
        "no visa sponsorship" in text or
        "does not provide sponsorship" in text
    )
    sponsorship = (
        "visa sponsorship available" in text or
        "will sponsor" in text or
        "sponsorship is available" in text
    )
    if no_sponsorship:
        return "No"
    if sponsorship:
        return "Yes"
    return "Unknown"

def extract_notes(text):
    notes = []
    lower = text.lower()

    for term in ("internship", "co-op", "part-time", "full-time", "onsite", "on-site", "hybrid", "remote"):
        if term in lower:
            notes.append(term.title().replace("On-Site", "Onsite"))

    for term in ("CPT", "OPT", "STEM OPT", "H-1B", "visa sponsorship"):
        if term.lower() in lower:
            notes.append(term)

    return "; ".join(dict.fromkeys(notes))

def parse_job(body, links, subject, sender):
    lines = clean_lines(body)
    text = "\n".join(lines)
    company = extract_company(lines, subject)
    role = extract_role(lines, company)

    link = select_job_link(links)
    source = get_source(sender)
    location = extract_location(lines)
    pay = extract_pay(lines)
    notes = extract_notes(text)

    return {
        "Company Name": company,
        "Role": role,
        "Timing": extract_timing((company + " " + role + " " + text)),
        "Deadline": "",
        "Deadline Type": "Unknown",
        "Job Posting Link": link,
        "Location": location,
        "Sector": "Verify",
        "Function": "Verify",
        "Pay": pay,
        "International Auth needed?": extract_auth(text),
        "Degree Level": extract_degree(text),
        "Notes": notes,
        "Date Added": datetime.now().strftime("%Y-%m-%d"),
        "Added By": "Energy Jobs Aggregator",
        "Source": source
    }

def normalize_url(url):
    if not url:
        return ""
    parts = urlsplit(url.strip())
    return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), parts.path.rstrip("/"), parts.query, ""))

def check_duplicates(jobs):
    seen_urls = set()
    seen_roles = set()

    for job in jobs:
        url = normalize_url(job["Job Posting Link"])
        role_key = (job["Company Name"].lower(), job["Role"].lower())

        if url and url in seen_urls:
            job["Import Status"] = "Needs Review"
            job["Duplicate Check"] = "Same link in this batch"
        elif all(role_key) and role_key in seen_roles:
            job["Import Status"] = "Needs Review"
            job["Duplicate Check"] = "Same company and role in this batch"
        elif not url:
            job["Import Status"] = "Needs Review"
            job["Duplicate Check"] = "No job link found"
        else:
            job["Import Status"] = "Pending"
            job["Duplicate Check"] = "No duplicate detected in this batch"

        if url:
            seen_urls.add(url)
        if all(role_key):
            seen_roles.add(role_key)

def main():
    service = get_gmail_service()
    query = (
    'newer_than:30d '
    '{from:handshake from:linkedin} '
    '-subject:"Verify your email address" '
    '-subject:"challenge closes soon"'
    )
    results = service.users().messages().list(
        userId="me", q=query, maxResults=10
    ).execute()

    messages = results.get("messages", [])
    print(f"Found {len(messages)} matching emails.")

    jobs = []
    for message in messages:
        detail = service.users().messages().get(
            userId="me", id=message["id"], format="full"
        ).execute()

        headers = detail.get("payload", {}).get("headers", [])
        info = {h["name"].lower(): h["value"] for h in headers}
        body, links = extract_email_content(detail.get("payload", {}))

        job = parse_job(
            body,
            links,
            info.get("subject", ""),
            info.get("from", "")
        )

        job["_Subject"] = info.get("subject", "")
        job["_BodyPreview"] = body[:1500]
        job["_LinkTexts"] = [link["text"] for link in links if link["text"]]

        jobs.append(job)

    check_duplicates(jobs)

    for index, job in enumerate(jobs, 1):
        print("\n" + "=" * 60)
        print(f"Job #{index} | Source: {job['Source']}")
        print("Import Status:", job["Import Status"])
        print("Duplicate Check:", job["Duplicate Check"])

        for field in JOB_FIELDS:
            print(f"{field}: {job[field]}")

        if not job["Company Name"] or not job["Role"] or not job["Job Posting Link"]:
            print("\n--- DEBUG: Incomplete Email ---")
            print("Subject:", job["_Subject"])
            print("Body Preview:")
            print(job["_BodyPreview"])
            print("Link Texts:", job["_LinkTexts"])

    print("\nDry Run complete. Google Sheets was not modified.")

if __name__ == "__main__":
    main()