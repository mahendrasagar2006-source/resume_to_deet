import re


EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
PHONE_RE = re.compile(r"(?<!\d)(?:\+?91[\s\-]?)?[6-9](?:[\s\-]?\d){9}(?!\d)")
PINCODE_RE = re.compile(r"(?<!\d)[1-9]\d{5}(?!\d)")
YEAR_RE = re.compile(r"\b(?:19|20)\d{2}\b")
LINKEDIN_RE = re.compile(r"(?:https?://)?(?:www\.)?linkedin\.com/in/[A-Za-z0-9_-]+/?", re.I)
GITHUB_RE = re.compile(r"(?:https?://)?(?:www\.)?github\.com/[A-Za-z0-9_-]+/?", re.I)
URL_RE = re.compile(r"https?://[^\s<>\"'()\[\]{}]+", re.I)
DATE_RANGE_RE = re.compile(
    r"(?P<start>(?:[A-Z][a-z]{2}\s+(?:19|20)\d{2})|(?:19|20)\d{2})"
    r"\s*(?:-|–|—|to)\s*"
    r"(?P<end>present|current|(?:[A-Z][a-z]{2}\s+(?:19|20)\d{2})|(?:19|20)\d{2})",
    re.I,
)
PERCENTAGE_RE = re.compile(r"\b(\d{2,3}(?:\.\d{1,2})?)\s*%", re.I)
CGPA_RE = re.compile(r"\b(\d(?:\.\d{1,2})?)\s*(?:cgpa|gpa|out of 10|/10)\b", re.I)


def unique(values):
    result = []
    seen = set()
    for value in values:
        cleaned = (value or "").strip()
        if cleaned and cleaned.lower() not in seen:
            seen.add(cleaned.lower())
            result.append(cleaned)
    return result


def find_emails(text: str) -> list:
    return unique(EMAIL_RE.findall(text or ""))


def find_phone(text: str) -> str:
    match = PHONE_RE.search(text or "")
    if not match:
        return ""
    digits = re.sub(r"\D", "", match.group(0))
    return digits[-10:]


def find_pincode(text: str) -> str:
    match = PINCODE_RE.search(text or "")
    return match.group(0) if match else ""


def find_years(text: str) -> list:
    return unique(YEAR_RE.findall(text or ""))


def find_urls(text: str) -> dict:
    source = text or ""
    linkedin = LINKEDIN_RE.search(source)
    github = GITHUB_RE.search(source)
    urls = unique([url.rstrip(".,;:") for url in URL_RE.findall(source)])

    portfolio = ""
    for url in urls:
        lowered = url.lower()
        if "linkedin.com" in lowered or "github.com" in lowered:
            continue
        portfolio = url
        break

    normalize = lambda value: value if not value else ("https://" + value if not value.startswith("http") else value)
    return {
        "linkedin": normalize(linkedin.group(0) if linkedin else ""),
        "github": normalize(github.group(0) if github else ""),
        "portfolio": portfolio,
    }


def find_percentage_or_cgpa(text: str) -> str:
    source = text or ""
    percentage = PERCENTAGE_RE.search(source)
    if percentage:
        return f"{percentage.group(1)}%"
    cgpa = CGPA_RE.search(source)
    if cgpa:
        return f"{cgpa.group(1)} CGPA"
    return ""


def find_date_ranges(text: str) -> list:
    return [match.group(0).strip() for match in DATE_RANGE_RE.finditer(text or "")]
