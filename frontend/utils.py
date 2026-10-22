import re


URL_PATTERN = re.compile(r"https?://[^\s]+")


def extract_url(text: str) -> tuple[str | None, str]:
    match = URL_PATTERN.search(text or "")
    if not match:
        return None, (text or "").strip()

    url = match.group(0).rstrip(".,);]")
    question = f"{text[: match.start()]} {text[match.end() :]}".strip()
    return url, " ".join(question.split())
