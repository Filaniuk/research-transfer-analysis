import logging
import re
from urllib.parse import unquote

from report_generator.sections.phase_01_overview.schemas import Kpi

log = logging.getLogger(__name__)

KPI_VALUE = re.compile(r"[0-9][0-9.,]*\+?( ?(%|€|EUR|Euro|Mio\.?|Mrd\.?|Tsd\.?|Millionen|Milliarden))*", re.IGNORECASE)
PERIOD = re.compile(r"\d{2}/\d{4} – \d{2}/\d{4}")
DATE = re.compile(r"(?:\b\d{1,2}\.)?(\d{1,2})[./](\d{4})")
PROFILE = re.compile(r"linkedin\.com/(in|company|school|showcase)/")


def checked(kpis: list[Kpi], material: str) -> list[Kpi]:
    """Numbers only, and the number must appear in the documents or search results."""
    kept = []
    for kpi in kpis:
        number = re.match(r"[0-9][0-9.,]*[0-9]|[0-9]", kpi.value.strip())
        spellings = {number.group(), number.group().translate(str.maketrans(",.", ".,"))} if number else set()
        if KPI_VALUE.fullmatch(kpi.value.strip()) and any(spelling in material for spelling in spellings):
            kept.append(kpi)
        else:
            log.info("overview: dropped KPI %s = %r (source %s)", kpi.label, kpi.value, kpi.source)
    return kept


def period_of(text: str | None, material: str) -> str | None:
    """'01.09.2024 - 31.08.2028' and '09/2024 – 08/2028' both as '09/2024 – 08/2028', if its years are in the material."""
    period = " – ".join(f"{int(month):02}/{year}" for month, year in DATE.findall(text or ""))
    in_material = all(year in material for year in re.findall(r"\d{4}", period))
    return period if PERIOD.fullmatch(period) and in_material else None


def verified_email(text: str, *candidates: str | None) -> str | None:
    return next((email for email in candidates if email and email.casefold() in text), None)


def verified_linkedin(text: str, *candidates: str | None) -> str | None:
    """Only profile or organization pages (not posts) that appear in what the model was given; decoded to read
    linkedin.com/in/andré-dürr instead of andr%C3%A9-d%C3%BCrr."""
    url = next((url for url in candidates if url and PROFILE.search(url) and url.casefold() in text), None)
    return unquote(url) if url else None
