import base64
from html.parser import HTMLParser
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]

class Parser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
    def handle_starttag(self, tag, attrs):
        if tag == "a":
            href = dict(attrs).get("href", "")
            if href.startswith("http"):
                self.links.append(href)

def decode(data):
    return base64.urlsafe_b64decode(data + "=" * (-len(data) % 4)).decode("utf-8", errors="replace")

def walk(part):
    result = []
    body = part.get("body", {}).get("data")
    if body:
        result.append((part.get("mimeType", ""), decode(body)))
    for child in part.get("parts", []):
        result.extend(walk(child))
    return result

creds = Credentials.from_authorized_user_file("token.json", SCOPES)
service = build("gmail", "v1", credentials=creds)

query = 'newer_than:30d {from:handshake from:jobs-noreply@linkedin.com}'
messages = service.users().messages().list(
    userId="me", q=query, maxResults=30
).execute().get("messages", [])

for msg in messages:
    data = service.users().messages().get(
        userId="me", id=msg["id"], format="full"
    ).execute()
    headers = {h["name"]: h["value"] for h in data["payload"].get("headers", [])}
    subject = headers.get("Subject", "")

    if any(x in subject.lower() for x in ["verify your email", "challenge", "mentorship", "new grad"]):
        continue

    urls = []
    for mime, body in walk(data["payload"]):
        if mime == "text/html":
            parser = Parser()
            parser.feed(body)
            urls.extend(parser.links)

    unique = list(dict.fromkeys(urls))
    print("\nSUBJECT:", subject[:110])
    print("URL COUNT:", len(unique))
    for url in unique[:3]:
        print("URL:", url[:220])
