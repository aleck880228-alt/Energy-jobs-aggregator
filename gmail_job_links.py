import base64
import re
from html.parser import HTMLParser

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]

class LinkParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.current_url = None
        self.current_text = ""

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            attrs = dict(attrs)
            self.current_url = attrs.get("href")
            self.current_text = ""

    def handle_data(self, data):
        if self.current_url:
            self.current_text += data

    def handle_endtag(self, tag):
        if tag == "a" and self.current_url:
            self.links.append(
                (self.current_text.strip(), self.current_url)
            )
            self.current_url = None
            self.current_text = ""


def decode_body(data):
    if not data:
        return ""
    return base64.urlsafe_b64decode(data + "=" * (-len(data) % 4)).decode(
        "utf-8", errors="replace"
    )


def get_parts(payload):
    parts = []

    if payload.get("body", {}).get("data"):
        parts.append((
            payload.get("mimeType", ""),
            decode_body(payload["body"]["data"])
        ))

    for part in payload.get("parts", []):
        parts.extend(get_parts(part))

    return parts


def main():
    creds = Credentials.from_authorized_user_file("token.json", SCOPES)
    service = build("gmail", "v1", credentials=creds)

    query = (
        'newer_than:30d '
        '{from:handshake from:jobs-noreply@linkedin.com} '
        '-subject:"Google challenge closes soon"'
    )

    results = service.users().messages().list(
        userId="me",
        q=query,
        maxResults=30
    ).execute()

    for message in results.get("messages", []):
        detail = service.users().messages().get(
            userId="me",
            id=message["id"],
            format="full"
        ).execute()

        headers = {
            h["name"]: h["value"]
            for h in detail.get("payload", {}).get("headers", [])
        }

        subject = headers.get("Subject", "")

        if any(word in subject.lower() for word in [
            "verify your email",
            "mentorship program",
            "new grad"
        ]):
            continue

        print("\n" + "=" * 60)
        print("Subject:", subject)
        print("From:", headers.get("From", ""))

        links = []

        for mime_type, body in get_parts(detail.get("payload", {})):
            if mime_type == "text/html":
                parser = LinkParser()
                parser.feed(body)
                links.extend(parser.links)

            elif mime_type == "text/plain":
                urls = re.findall(r'https?://\S+', body)
                links.extend(("", url.rstrip(".,);")) for url in urls)

        seen = set()
        for text, url in links:
            if url not in seen:
                seen.add(url)
                print("Link text:", text[:120])
                print("URL:", url)


if __name__ == "__main__":
    main()
