import re
import json
import argparse
import requests

from datetime import date
from html.parser import HTMLParser
from urllib.parse import urlparse


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.text = []
        self.meta = {}
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)

        if tag in ("script", "style", "noscript"):
            self.skip += 1

        if tag == "meta":
            key = attrs.get("name") or attrs.get("property")
            value = attrs.get("content")
            if key and value:
                self.meta[key.lower()] = value.strip()

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript") and self.skip:
            self.skip -= 1

    def handle_data(self, data):
        if not self.skip and data.strip():
            self.text.append(data.strip())


def clean(value):
    return re.sub(r"\s+", " ", value or "").strip()


def find_first(patterns, text):
    for pattern in patterns:
        match = re.search(pattern, text, re.I)
        if match:
            return clean(match.group(1))
    return ""


def fetch_job(url):
    parsed = urlparse(url)

    if parsed.scheme != "https" or not parsed.netloc:
        raise ValueError("請提供有效的 HTTPS 職缺網址。")

    response = requests.get(
        url,
        timeout=25,
        headers={"User-Agent": "Mozilla/5.0"}
    )
    response.raise_for_status()

    if "/access" in response.url or "/login" in response.url:
        raise ValueError("此頁面需要登入，請改用雇主公開職缺頁。")

    parser = PageParser()
    parser.feed(response.text)

    title_match = re.search(
        r"<title[^>]*>(.*?)</title>",
        response.text,
        re.I | re.S
    )

    title = clean(title_match.group(1)) if title_match else ""
    text = clean(" ".join(parser.text))

    return {
        "url": response.url,
        "title": title,
        "text": text,
        "html": response.text,
    }


def build_preview(page):
    text = page["text"]
    html = page["html"]
    title = page["title"]
    url = page["url"]

    role = re.sub(
        r"\s*Job Details.*$",
        "",
        title,
        flags=re.I
    )
    role = re.sub(r"\s*\|\s*Dominion Energy.*$", "", role, flags=re.I)
    role = clean(role)

    company = "Dominion Energy" if "dominionenergy.com" in url else ""

    deadline = find_first([
        r'"validThrough"\s*:\s*"(\d{4}-\d{2}-\d{2})',
        r"validThrough[^0-9]{0,30}(\d{4}-\d{2}-\d{2})",
    ], html)

    if deadline:
        try:
            deadline = date.fromisoformat(deadline).strftime("%b %d, %Y")
        except ValueError:
            pass

    pay = find_first([
        r"Hourly Rate:\s*(\$[\d,.]+\s*-\s*\$[\d,.]+)",
        r"(\$[\d,.]+\s*-\s*\$[\d,.]+\s*(?:/hr|per hour))",
    ], text)

    location = find_first([
        r"([A-Z][A-Za-z .'-]+,\s*[A-Z]{2}\s+\d{5})",
    ], text)

    sponsorship = find_first([
        r"(At this time, [^.]*cannot transfer or sponsor[^.]*\.)",
        r"([^.]*will not sponsor[^.]*\.)",
    ], text)

    graduation = find_first([
        r"(Fall 20\d{2} or later)",
        r"(Spring 20\d{2} or later)",
    ], text)

    degree = find_first([
        r"(bachelor'?s or master'?s degree[^.]{0,160})",
        r"(bachelor'?s degree[^.]{0,120})",
        r"(master'?s degree[^.]{0,120})",
    ], text)

    timing = (
        "Summer"
        if re.search(r"\bsummer intern(ship)?\b", text, re.I)
        else "Verify"
    )

    deadline_type = "Hard" if deadline else "Unknown"

    notes = [
        "Source: Public employer career page.",
        "Employment type: Internship.",
    ]

    if sponsorship:
        notes.append("Employer visa statement: " + sponsorship)

    if graduation:
        notes.append("Graduation requirement: " + graduation)

    if degree:
        notes.append("Degree requirement: " + degree)

    return {
        "Company Name": company,
        "Role": role,
        "Timing": timing,
        "Deadline": deadline,
        "Deadline Type": deadline_type,
        "Job Posting Link": url,
        "Location": location,
        "Sector": "Utility" if company else "Verify",
        "Function": "General" if re.search(r"\bintern\b|\brotational\b", role, re.I) else "Verify",
        "Pay": pay,
        "International Auth needed?": "Unknown",
        "Degree Level": "Verify" if degree else "Unknown",
        "Notes": " ".join(notes),
        "Date Added": date.today().isoformat(),
        "Added By": "Energy Jobs Aggregator",
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", required=True)
    args = parser.parse_args()

    page = fetch_job(args.url)
    row = build_preview(page)

    print("\n===== JOB PREVIEW =====\n")
    print(json.dumps(row, ensure_ascii=False, indent=2))
    print("\n目前僅產生預覽，尚未寫入 Google Sheets。")


if __name__ == "__main__":
    main()
