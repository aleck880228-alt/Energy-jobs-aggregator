import logging
import re
from datetime import datetime, timezone
from typing import Dict, List, Optional
from urllib.parse import (
    parse_qsl,
    urlencode,
    urlparse,
    urlunparse,
)

logging.basicConfig(
    level="INFO",
    format="%(asctime)s %(levelname)s %(message)s",
)

log = logging.getLogger("energy-jobs")

# ============================================================
# 1. Google Sheets structure
# ============================================================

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

ADDED_BY = "Energy Jobs Aggregator"


# ============================================================
# 2. Energy and sustainability keywords
# ============================================================

ENERGY_TERMS = [
    "energy",
    "renewable energy",
    "renewables",
    "solar",
    "wind energy",
    "offshore wind",
    "battery",
    "bess",
    "energy storage",
    "power grid",
    "electric grid",
    "transmission",
    "distribution",
    "electricity market",
    "energy market",
    "virtual power plant",
    "vpp",
    "hydrogen",
    "fuel cell",
    "decarbonization",
    "decarbonisation",
    "energy efficiency",
    "energy management",
    "electric utility",
    "power utility",
    "geothermal",
    "carbon management",
    "carbon capture",
    "carbon removal",
    "clean energy",
    "climate technology",
    "climate tech",
    "clean technology",
    "clean tech",
    "battery technology",
    "power generation",
    "power systems",
    "electric vehicle",
    "ev charging",
    "demand response",
    "microgrid",
    "distributed energy",
    "energy transition",
    "energy consulting",
    "energy finance",
    "energy policy",
]

# Generic words such as "climate" or "sustainability" alone
# are not sufficient to qualify a job as energy-related.


# ============================================================
# 3. Sector classification
# ============================================================

SECTOR_RULES = {
    "Grid Operator": [
        "independent system operator",
        "regional transmission organization",
        "grid operator",
        "iso ",
        "rto ",
    ],
    "Utility": [
        "electric utility",
        "energy utility",
        "electric company",
        "power company",
        "public utility",
        "utility company",
    ],
    "Investor": [
        "venture capital",
        "private equity",
        "investment firm",
        "infrastructure fund",
        "asset management",
        "investment management",
        "infrastructure investor",
    ],
    "Consulting": [
        "consulting firm",
        "management consulting",
        "energy consulting",
        "sustainability consulting",
        "strategy consulting",
        "advisory firm",
    ],
    "OEM & Manufacturer": [
        "original equipment manufacturer",
        "equipment manufacturer",
        "battery manufacturer",
        "solar manufacturer",
        "wind turbine manufacturer",
        "inverter manufacturer",
        "manufacturer",
        "manufacturing",
    ],
    "IPP & Developer": [
        "independent power producer",
        "renewable energy developer",
        "power developer",
        "energy developer",
        "project developer",
        "independent power",
        "ipp",
        "renewable energy project development",
        "renewable project development",
    ],
}


# ============================================================
# 4. Function classification
# ============================================================

FUNCTION_RULES = {
    "Investing": [
        "investment analyst",
        "investment associate",
        "investor",
        "portfolio manager",
        "venture capital",
        "private equity",
        "investment management",
        "investment principal",
    ],
    "Finance": [
        "project finance",
        "corporate finance",
        "financial analyst",
        "financial planning",
        "fp&a",
        "accounting",
        "treasury",
        "finance manager",
        "finance analyst",
        "financial modeling",
    ],
    "Development": [
        "project development",
        "renewable development",
        "development manager",
        "project developer",
        "origination",
        "site acquisition",
        "permitting manager",
        "development analyst",
    ],
    "Commercial": [
        "commercial",
        "sales",
        "account executive",
        "partnerships",
        "power trading",
        "energy trading",
        "offtake",
        "ppa",
    ],
    "Strategy": [
        "corporate strategy",
        "strategy",
        "strategic planning",
        "business analyst",
        "market analyst",
        "strategic initiatives",
    ],
    "BizOps": [
        "business operations",
        "bizops",
        "business operations analyst",
        "chief of staff",
        "operational excellence",
    ],
    "Consulting": [
        "consultant",
        "consulting",
        "advisory",
    ],
}


# ============================================================
# 5. Basic text and URL utilities
# ============================================================


def clean_text(value) -> str:
    """Convert a value into clean, single-line text."""

    if value is None:
        return ""

    return re.sub(r"\s+", " ", str(value)).strip()


def normalize_url(url: str) -> str:
    """
    Normalize URLs for duplicate checking.

    The original URL is preserved in the actual spreadsheet row.
    Only common tracking parameters are removed for comparison.
    """

    url = clean_text(url)

    if not url:
        return ""

    # Handle Markdown links.
    if url.startswith("[") and "](" in url and url.endswith(")"):
        url = url[url.find("](") + 2 : -1]

    try:
        parsed = urlparse(url)

        if parsed.scheme.lower() not in {"http", "https"}:
            return ""

        if not parsed.netloc:
            return ""

        tracking_parameters = {
            "fbclid",
            "gclid",
            "mc_cid",
            "mc_eid",
            "utm_source",
            "utm_medium",
            "utm_campaign",
            "utm_term",
            "utm_content",
            "utm_id",
        }

        query = [
            (key, value)
            for key, value in parse_qsl(
                parsed.query,
                keep_blank_values=True,
            )
            if key.lower() not in tracking_parameters
        ]

        return urlunparse(
            (
                parsed.scheme.lower(),
                parsed.netloc.lower(),
                parsed.path.rstrip("/"),
                parsed.params,
                urlencode(query),
                "",
            )
        )

    except Exception:
        return ""


def normalize_text_key(value: str) -> str:
    """Normalize company and role names for duplicate checking."""

    value = clean_text(value).lower()
    value = re.sub(r"[^\w\s]", " ", value)
    value = re.sub(r"\s+", " ", value)

    return value.strip()


# ============================================================
# 6. Energy relevance
# ============================================================


def is_energy_relevant(text: str) -> bool:
    """
    Check whether the job contains a relevant energy keyword.

    Generic terms such as climate or sustainability alone
    are intentionally excluded.
    """

    text = clean_text(text).lower()

    return any(keyword in text for keyword in ENERGY_TERMS)


# ============================================================
# 7. Sector classification
# ============================================================


def classify_sector(text: str, company: str = "") -> str:

    combined = f"{company} {text}".lower()

    for sector, terms in SECTOR_RULES.items():

        if any(term in combined for term in terms):
            return sector

    startup_signals = [
        "startup",
        "start-up",
        "early-stage",
        "venture-backed",
    ]

    climate_signals = [
        "climate technology",
        "climate tech",
        "clean technology",
        "clean tech",
        "energy technology",
        "battery technology",
        "carbon removal",
        "decarbonization technology",
    ]

    if any(term in combined for term in startup_signals) and any(
        term in combined for term in climate_signals
    ):
        return "Climate Tech Startup"

    return "Verify"


# ============================================================
# 8. Function classification
# ============================================================


def classify_function(
    title: str,
    description: str = "",
) -> str:

    title_text = clean_text(title).lower()
    description_text = clean_text(description).lower()

    # Explicit consulting titles take priority.
    consulting_titles = [
        "consultant",
        "consulting",
        "advisory",
    ]

    if any(term in title_text for term in consulting_titles):
        return "Consulting"

    # Prioritize the job title before the description.
    for text in [title_text, description_text]:

        for function, terms in FUNCTION_RULES.items():

            if any(term in text for term in terms):
                return function

    # General is reserved for less specialized positions.
    if any(
        term in title_text
        for term in [
            "intern",
            "co-op",
            "cooperative",
            "general associate",
            "rotational program",
            "program coordinator",
        ]
    ):
        return "General"

    return "Verify"


# ============================================================
# 9. Timing classification
# ============================================================


def classify_timing(
    title: str,
    description: str,
) -> str:

    text = f"{title} {description}".lower()

    summer = bool(
        re.search(
            r"\b(summer|may\s*(?:to|-|through)\s*august|"
            r"june\s*(?:to|-)\s*august)\b",
            text,
        )
    )

    in_semester = bool(
        re.search(
            r"\b(fall|autumn|winter|spring|semester|academic year|"
            r"school year|co[\s-]?op|during the school year|"
            r"during the academic year)\b",
            text,
        )
    )

    year_round = bool(
        re.search(
            r"\b(year[\s-]?round|throughout the year|all year)\b",
            text,
        )
    )

    if year_round or (summer and in_semester):
        return "Both"

    if summer:
        return "Summer"

    if in_semester:
        return "In-Semester"

    return "Verify"


# ============================================================
# 10. Deadline classification
# ============================================================


def extract_deadline(description: str) -> str:

    text = clean_text(description)

    patterns = [
        r"\b(20\d{2}-\d{1,2}-\d{1,2})\b",
        r"\b((?:January|February|March|April|May|June|July|"
        r"August|September|October|November|December)"
        r"\s+\d{1,2},?\s+20\d{2})\b",
        r"\b(\d{1,2}/\d{1,2}/20\d{2})\b",
    ]

    for pattern in patterns:

        match = re.search(
            pattern,
            text,
            re.IGNORECASE,
        )

        if match:
            return match.group(1)

    return ""


def deadline_type(description: str) -> str:

    text = clean_text(description).lower()

    rolling_terms = [
        "rolling basis",
        "reviewed on a rolling basis",
        "applications reviewed as received",
        "until filled",
        "open until filled",
    ]

    if any(term in text for term in rolling_terms):
        return "Rolling"

    approximate_terms = [
        "anticipated deadline",
        "expected deadline",
        "target application date",
        "estimated closing date",
        "approximately",
        "around the end of",
    ]

    if any(term in text for term in approximate_terms):
        return "Approx."

    has_deadline_language = bool(
        re.search(
            r"\b(apply by|application deadline|applications close|"
            r"closing date|submit your application by|deadline is)\b",
            text,
        )
    )

    if has_deadline_language and extract_deadline(description):
        return "Hard"

    return "Unknown"


# ============================================================
# 11. Degree classification
# ============================================================


def degree_level(description: str) -> str:
    text = clean_text(description).lower()

    if any(
        term in text
        for term in [
            "any degree",
            "degree in any field",
            "all degree levels",
            "no degree required",
        ]
    ):
        return "Any"

    if re.search(r"\b(ph\.?d\.?|doctorate)\b", text):
        return "PhD"

    if re.search(
        r"\b(master'?s?\s+degree|master'?s|m\.?s\.?|mba)\b",
        text,
    ):
        return "Master's"

    if re.search(
        r"\b(bachelor'?s?\s+degree|bachelor'?s|b\.?s\.?|undergraduate degree)\b",
        text,
    ):
        return "Bachelor's"

    return ""


# ============================================================
# 12. International work authorization
# ============================================================


def international_auth(description: str) -> str:
    """
    Only classify explicit employer statements.

    Yes = explicit sponsorship availability.
    No = explicit statement that sponsorship is unavailable.
    Unknown = insufficient information.
    """

    text = clean_text(description).lower()

    explicit_no = [
        "will not sponsor",
        "will not provide sponsorship",
        "unable to sponsor",
        "no sponsorship available",
        "cannot sponsor",
        "does not provide sponsorship",
        "not eligible for sponsorship",
        "without current or future sponsorship",
        "sponsorship is not available",
        "must be authorized to work without sponsorship",
    ]

    explicit_yes = [
        "visa sponsorship available",
        "will sponsor",
        "sponsorship is available",
        "sponsor employment visa",
        "immigration sponsorship available",
        "we provide visa sponsorship",
        "eligible for visa sponsorship",
    ]

    if any(term in text for term in explicit_no):
        return "No"

    if any(term in text for term in explicit_yes):
        return "Yes"

    return "Unknown"


# ============================================================
# 13. Pay formatting
# ============================================================


def format_pay(item: Dict) -> str:

    low = item.get("salary_min")
    high = item.get("salary_max")

    currency = item.get("salary_currency") or "USD"

    try:
        if low is not None and high is not None:
            return f"{currency} {float(low):,.0f}" f"–{float(high):,.0f}"

        if low is not None:
            return f"From {currency} {float(low):,.0f}"

        if high is not None:
            return f"Up to {currency} {float(high):,.0f}"

    except (TypeError, ValueError):
        pass

    return clean_text(item.get("salary_description"))


# ============================================================
# 14. Notes
# ============================================================


def build_notes(
    description: str,
    posted: str = "",
    source: str = "",
) -> str:
    notes = []

    if posted:
        notes.append(f"Posted: {clean_text(posted)}")

    if source:
        notes.append(f"Source: {clean_text(source)}")

    text = clean_text(description)

    visa_keywords = [
        "CPT",
        "OPT",
        "STEM OPT",
        "H-1B",
        "visa sponsorship",
        "work authorization",
        "authorized to work",
        "immigration sponsorship",
    ]

    sentences = re.split(r"(?<=[.!?])\s+", text)

    for keyword in visa_keywords:
        for sentence in sentences:
            if re.search(re.escape(keyword), sentence, re.IGNORECASE):
                notes.append(f"Work authorization: {sentence.strip()}")
                return " | ".join(notes)

    return " | ".join(notes)


# ============================================================
# 15. Main job parser
# ============================================================


def make_row(
    company,
    title,
    description,
    url,
    location,
    pay="",
    posted="",
    source="",
) -> Optional[List[str]]:
    """
    Convert one job into the original 15-column structure.

    Returns None if required information is missing or
    the job does not meet the energy relevance filter.
    """

    company = clean_text(company)
    title = clean_text(title)
    description = clean_text(description)
    original_url = clean_text(url)

    if (
        original_url.startswith("[")
        and "](" in original_url
        and original_url.endswith(")")
    ):
        original_url = original_url[original_url.find("](") + 2 : -1]

    location = clean_text(location)
    pay = clean_text(pay)

    if not company or not title or not original_url:
        return None

    # Validate URL but preserve the original URL in the Sheet.
    if not normalize_url(original_url):
        return None

    combined = f"{title} {description}"

    if not is_energy_relevant(combined):
        return None

    timing = classify_timing(title, description)

    deadline = extract_deadline(description)

    deadline_category = deadline_type(description)

    sector = classify_sector(
        combined,
        company,
    )

    function = classify_function(
        title,
        description,
    )

    degree = degree_level(description)

    visa = international_auth(description)

    today = datetime.now(timezone.utc).date().isoformat()

    notes = build_notes(
        description,
        posted,
        source,
    )

    return [
        company,
        title,
        timing,
        deadline,
        deadline_category,
        original_url,
        location,
        sector,
        function,
        pay,
        visa,
        degree,
        notes,
        today,
        ADDED_BY,
    ]


# ============================================================
# 16. Duplicate detection
# ============================================================


def deduplicate_rows(
    rows: List[List[str]],
    existing_rows: Optional[List[List[str]]] = None,
) -> List[List[str]]:
    """
    Remove duplicates using:
    1. Normalized job posting URL
    2. Company Name + Role

    Does not modify any existing spreadsheet data.
    """

    existing_rows = existing_rows or []

    url_col = HEADERS.index("Job Posting Link")
    company_col = HEADERS.index("Company Name")
    role_col = HEADERS.index("Role")

    existing_urls = set()
    existing_roles = set()

    for row in existing_rows:

        if len(row) > url_col:

            url_key = normalize_url(row[url_col])

            if url_key:
                existing_urls.add(url_key)

        if len(row) > role_col:

            company_key = normalize_text_key(row[company_col])

            role_key = normalize_text_key(row[role_col])

            if company_key and role_key:
                existing_roles.add((company_key, role_key))

    new_urls = set()
    new_roles = set()

    unique_rows = []

    for row in rows:

        if len(row) != len(HEADERS):
            log.warning(
                "Skipping row with incorrect column count: %s",
                len(row),
            )
            continue

        url_key = normalize_url(row[url_col])

        company_key = normalize_text_key(row[company_col])

        role_key = normalize_text_key(row[role_col])

        role_pair = (company_key, role_key)

        if not url_key:
            log.warning(
                "Skipping row with invalid URL: %s",
                row[role_col],
            )
            continue

        if (
            url_key in existing_urls
            or url_key in new_urls
            or role_pair in existing_roles
            or role_pair in new_roles
        ):
            continue

        unique_rows.append(row)

        new_urls.add(url_key)
        new_roles.add(role_pair)

    return unique_rows


# ============================================================
# 17. Dry Run preview
# ============================================================


def preview_rows(
    rows: List[List[str]],
) -> None:
    """Print job records without writing to Google Sheets."""

    print("\n" + "=" * 65)
    print("ENERGY JOBS AGGREGATOR | DRY RUN")
    print("=" * 65)

    print(f"Total jobs: {len(rows)}")

    for index, row in enumerate(rows, 1):

        print("\n" + "-" * 65)
        print(f"Job #{index}")

        for header, value in zip(HEADERS, row):
            print(f"{header}: {value}")

    print("\n" + "=" * 65)
    print("DRY RUN COMPLETE")
    print("No Google Sheets data was modified.")
    print("=" * 65)


# ============================================================
# 18. Main entry point
# ============================================================


def main():

    print("=" * 65)
    print("Energy Jobs Aggregator")
    print("=" * 65)

    print("Core job-processing module loaded successfully.")
    print(f"Spreadsheet columns: {len(HEADERS)}")

    print("\nCurrent mode: DRY RUN")
    print("No external sources will be accessed.")
    print("No Google Sheets data will be modified.")

    print("\nNext step: connect Gmail Reader to make_row() " "and deduplicate_rows().")


if __name__ == "__main__":
    main()
