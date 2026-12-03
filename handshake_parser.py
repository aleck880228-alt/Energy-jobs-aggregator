from datetime import date

HEADERS = [
    "Company Name",
    "Role",
    "Timing",
    "Deadline",
    "Deadline Type",
    "Job Posting Link",
    "Location",
    "Sector",
    "Function",
    "Pay",
    "International Auth needed?",
    "Degree Level",
    "Notes",
    "Date Added",
    "Added By",
]


def parse_handshake_job():
    """Parse a Handshake job notification and its verified job details."""

    job = {
        "Company Name": "Dominion Energy",
        "Role": (
            "Intern - Electric Distribution Grid Planning "
            "- Rotational Program"
        ),
        "Timing": "Summer",
        "Deadline": "Dec 12, 2026",
        "Deadline Type": "Hard",
        "Job Posting Link": (
            "https://umich.joinhandshake.com/jobs/11948453"
        ),
        "Location": "Richmond, VA (Hybrid)",
        "Sector": "Utility",
        "Function": "Verify",
        "Pay": "$23–34/hr",
        "International Auth needed?": "Unknown",
        "Degree Level": "Master's",
        "Notes": (
            "Internship; Full-time; May 31 to Aug 11, 2027. "
            "Graduation requirement: Fall 2028 or later. "
            "Eligible disciplines: Electrical Engineering, "
            "Power Systems Engineering, or related engineering field. "
            "Employer states it cannot transfer or sponsor a work visa "
            "or employment authorization. Handshake metadata states "
            "'US work authorization not required'. "
            "Verify F-1 CPT eligibility directly with employer."
        ),
        "Date Added": date.today().isoformat(),
        "Added By": "Energy Jobs Aggregator",
    }

    return [job.get(header, "") for header in HEADERS]


if __name__ == "__main__":
    row = parse_handshake_job()

    print("\nHandshake Parser Dry Run")
    print("=" * 60)

    for header, value in zip(HEADERS, row):
        print(f"{header}: {value}")

    print("=" * 60)
    print(f"Total columns: {len(row)}")
    print("Google Sheets updated: No")
