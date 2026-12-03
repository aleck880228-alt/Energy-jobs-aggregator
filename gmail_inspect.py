from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]

creds = Credentials.from_authorized_user_file("token.json", SCOPES)
service = build("gmail", "v1", credentials=creds)

query = 'newer_than:30d {from:handshake from:linkedin}'

results = service.users().messages().list(
    userId="me",
    q=query,
    maxResults=10
).execute()

messages = results.get("messages", [])

for i, message in enumerate(messages, start=1):
    detail = service.users().messages().get(
        userId="me",
        id=message["id"],
        format="metadata",
        metadataHeaders=["From", "Subject", "Date"]
    ).execute()

    headers = {
        h["name"]: h["value"]
        for h in detail.get("payload", {}).get("headers", [])
    }

    print(f"\n--- Email {i} ---")
    print("From:", headers.get("From", ""))
    print("Subject:", headers.get("Subject", ""))
    print("Date:", headers.get("Date", ""))
