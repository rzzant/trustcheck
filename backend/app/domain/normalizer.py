import re
import unicodedata
from urllib.parse import urlparse

from app.domain.entities import ExtractedIndicator, NormalizedInput

# Zero-width, directional formatting, and BOM characters commonly used to evade filters
_INVISIBLE_CHARS_RE = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff\u00ad]")
_WHITESPACE_RE = re.compile(r"\s+")

# Obfuscated schemes and dot tricks (e.g. hxxps://sbi-kyc[.]in, sbi-kyc [.] xyz)
_HXXP_RE = re.compile(r"\bhxxps?(?:\[:\]|:)//", re.IGNORECASE)
_SCHEME_OBFUSCATION_RE = re.compile(r"\b(https?)\[:\]//", re.IGNORECASE)
_BRACKET_DOT_RE = re.compile(r"\s*(?:\[\.\]|\(\.\)|\{dot\})\s*|\s+dot\s+", re.IGNORECASE)
_SHORTENER_HOST_PART = r"(?:bit\.ly|rb\.gy|cutt\.ly|is\.gd|shorturl\.at|ow\.ly|tiny\.cc|goo\.gl)"
_BARE_TLD_PART = (
    r"(?:com|in|co\.in|org\.in|gov\.in|nic\.in|bank\.in|org|net|xyz|top|tk|ml|ga|cf|gq|"
    r"info|biz|click|link|online|site|club|shop|vip|icu|cfd|buzz|work|live|pro|me|io|co)"
)
_URL_RE = re.compile(
    rf"(?:https?://[^\s<>\"'()]+)|(?:\b{_SHORTENER_HOST_PART}(?:/[^\s<>\"'()]*)?)|(?:\b(?:[a-z0-9-]+\.)+{_BARE_TLD_PART}(?:/[^\s<>\"'()]*)?)",
    re.IGNORECASE,
)

# Indian mobile numbers (+91 / 91 / 0 optional, starting with 6-9; supports 5-5, 3-3-4, 4-6, 4-3-3)
_INDIAN_PHONE_RE = re.compile(
    r"(?<!\d)(?:(?:\+?91|0)[\s\-]?)?"
    r"([6-9](?:\d{4}[\s\-]?\d{5}|\d{2}[\s\-]?\d{3}[\s\-]?\d{4}|\d{3}[\s\-]?\d{6}|\d{3}[\s\-]?\d{3}[\s\-]?\d{3}))"
    r"(?!\d)"
)

_DEVANAGARI_DIGITS_TRANS = str.maketrans("०१२३४५६७८९", "0123456789")

# Known UPI PSP handles so normal email addresses (gmail.com, outlook.com) aren't misclassified
_UPI_HANDLE_SUFFIXES = (
    "okaxis",
    "okicici",
    "okhdfcbank",
    "oksbi",
    "ybl",
    "ibl",
    "axl",
    "paytm",
    "ptyes",
    "ptaxis",
    "ptsbi",
    "pthdfc",
    "upi",
    "apl",
    "rapl",
    "waaxis",
    "wahdfcbank",
    "waicici",
    "wasbi",
    "sbi",
    "icici",
    "hdfcbank",
    "axisbank",
    "kotak",
    "barodampay",
    "indus",
    "federal",
    "fbl",
    "idbi",
    "pnb",
    "cnrb",
    "boi",
    "pingpay",
    "jupiteraxis",
    "naviaxis",
    "sliceaxis",
    "freecharge",
    "airtel",
    "jio",
    "okbizaxis",
    "yesbank",
    "yesbankltd",
    "idfcbank",
    "idfcfirst",
    "aubank",
    "sbipay",
    "ikwik",
    "ptm",
    "unionbankofindia",
    "indianbank",
    "postbank",
)
_UPI_RE = re.compile(
    rf"\b([a-zA-Z0-9.\-_]{{2,64}}@(?:{'|'.join(_UPI_HANDLE_SUFFIXES)}))\b",
    re.IGNORECASE,
)

_AMOUNT_RE = re.compile(
    r"(?:₹|rs\.?|inr)\s*\d[\d,]*(?:\.\d{1,2})?(?:\s*(?:lakh|lac|lakhs|crore|cr|k))?"
    r"|\b\d[\d,]*(?:\.\d{1,2})?\s*(?:rupees|rs\.?|inr|lakh|lac|lakhs|crore)\b",
    re.IGNORECASE,
)

_BRANDS: tuple[str, ...] = (
    "sbi",
    "state bank of india",
    "hdfc",
    "icici",
    "axis bank",
    "kotak",
    "pnb",
    "bank of baroda",
    "canara bank",
    "union bank",
    "paytm",
    "phonepe",
    "gpay",
    "google pay",
    "bhim",
    "npci",
    "rbi",
    "trai",
    "cbi",
    "ed",
    "ncb",
    "income tax",
    "uidai",
    "aadhaar",
    "pan",
    "epfo",
    "india post",
    "fedex",
    "dhl",
    "bluedart",
    "delhivery",
    "amazon",
    "flipkart",
    "meesho",
    "bescom",
    "msedcl",
    "bses",
    "tata power",
    "anydesk",
    "teamviewer",
    "quicksupport",
)

_URGENCY_PHRASES: tuple[str, ...] = (
    "immediately",
    "urgent",
    "within 24 hours",
    "within 2 hours",
    "today night",
    "tonight",
    "last warning",
    "final notice",
    "will be blocked",
    "will be suspended",
    "will be disconnected",
    "account blocked",
    "account suspended",
    "legal action",
    "arrest warrant",
    "digital arrest",
    "turant",
    "abhi",
    "aaj hi",
    "aaj raat",
    "band ho jayega",
    "block ho jayega",
    "disconnect ho jayega",
    "जल्दी",
    "तुरंत",
    "आज ही",
    "बंद हो जाएगा",
    "ब्लॉक हो जाएगा",
)

# Hinglish transliteration normalization lexicon for common scam spellings (applied in-place)
_HINGLISH_ALIASES: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\b(?:khaata|khataa)\b"), "khata"),
    (re.compile(r"\b(?:khatam|khtm)\b"), "band"),
    (re.compile(r"\b(?:paisa|paisee)\b"), "paise"),
    (re.compile(r"\b(?:rupya|rupaiye|rupaye|rupiya)\b"), "rupees"),
    (re.compile(r"\b(?:bijali|bijlee)\b"), "bijli"),
    (re.compile(r"\b(?:jaega|jaayega|jayga)\b"), "jayega"),
    (re.compile(r"\b(?:jaegi|jaayegi|jaygi)\b"), "jayegi"),
    (re.compile(r"\b(?:karey|karen)\b"), "karein"),
    (re.compile(r"\b(?:dalen|daalen|daalo|dale)\b"), "daalein"),
    (re.compile(r"\b(?:bhejen|bheje|bhejo)\b"), "bhejein"),
    (re.compile(r"\b(?:kamaiye|kamayein|kamaayein|kamao)\b"), "kamaye"),
    (re.compile(r"\b(?:sampark\s+kare|sampark\s+karo)\b"), "sampark karein"),
    (re.compile(r"के\.?\s*वाई\.?\s*सी\.?"), "केवाईसी"),
    (re.compile(r"यू\.?\s*पी\.?\s*आई\.?"), "यूपीआई"),
    (re.compile(r"कमाएँ"), "कमाएं"),
)


def normalize_text(raw: str) -> str:
    """Apply Unicode NFKC normalization, strip invisible chars, and normalize whitespace."""
    nfkc = unicodedata.normalize("NFKC", raw)
    stripped = _INVISIBLE_CHARS_RE.sub("", nfkc)
    deobfuscated = _HXXP_RE.sub(
        lambda m: "https://" if "s" in m.group(0).lower() else "http://", stripped
    )
    deobfuscated = _SCHEME_OBFUSCATION_RE.sub(r"\1://", deobfuscated)
    deobfuscated = _BRACKET_DOT_RE.sub(".", deobfuscated)
    return _WHITESPACE_RE.sub(" ", deobfuscated).strip()


def mask_phone(phone_digits: str) -> str:
    """Mask an Indian 10-digit phone number while preserving last 4 digits."""
    digits = re.sub(r"\D", "", phone_digits.translate(_DEVANAGARI_DIGITS_TRANS))[-10:]
    if len(digits) < 4:
        return "***"
    return f"+91******{digits[-4:]}"


def mask_upi(upi_id: str) -> str:
    """Mask the local part of a UPI ID while keeping the PSP handle visible."""
    if "@" not in upi_id:
        return "***"
    local, handle = upi_id.split("@", 1)
    prefix = local[:2] if len(local) > 2 else local[:1]
    return f"{prefix}***@{handle.lower()}"


def mask_url(url: str) -> str:
    """Strip query parameters and fragments from a URL for safe display."""
    candidate = url if url.lower().startswith(("http://", "https://")) else f"https://{url}"
    parsed = urlparse(candidate)
    host = parsed.netloc.split("@")[-1].lower()
    path = parsed.path if parsed.path and parsed.path != "/" else ""
    if len(path) > 32:
        path = path[:32] + "..."
    return f"{host}{path}" if host else url[:48]


def redact_pii_in_fragment(text: str) -> str:
    """Redact phone numbers, UPI IDs, and URL query strings inside evidence snippets."""
    digit_normalized = text.translate(_DEVANAGARI_DIGITS_TRANS)
    redacted = _INDIAN_PHONE_RE.sub(lambda m: mask_phone(m.group(1)), digit_normalized)
    redacted = _UPI_RE.sub(lambda m: mask_upi(m.group(1)), redacted)
    return redacted[:180]


def _apply_hinglish_aliases(lower_text: str) -> str:
    normalized = lower_text.translate(_DEVANAGARI_DIGITS_TRANS)
    for pattern, target in _HINGLISH_ALIASES:
        normalized = pattern.sub(target, normalized)
    return normalized


def _extract_urls_and_domains(text: str) -> tuple[tuple[str, ...], tuple[str, ...]]:
    urls: list[str] = []
    domains: list[str] = []
    seen_urls: set[str] = set()
    seen_domains: set[str] = set()

    for match in _URL_RE.finditer(text):
        raw_url = match.group(0).rstrip(".,;:!?)]")
        if "@" in raw_url and "://" not in raw_url:
            continue
        lower_url = raw_url.lower()
        if lower_url not in seen_urls:
            seen_urls.add(lower_url)
            urls.append(raw_url)
        candidate = (
            lower_url if lower_url.startswith(("http://", "https://")) else f"https://{lower_url}"
        )
        host = urlparse(candidate).netloc.split("@")[-1].split(":")[0]
        if host and host not in seen_domains:
            seen_domains.add(host)
            domains.append(host)

    return tuple(urls), tuple(domains)


def normalize_and_extract(raw_text: str) -> NormalizedInput:
    """Normalize input text and extract privacy-safe typed entities."""
    normalized = normalize_text(raw_text)
    lowered = _apply_hinglish_aliases(normalized.lower())
    digit_normalized = normalized.translate(_DEVANAGARI_DIGITS_TRANS)

    urls, domains = _extract_urls_and_domains(normalized)

    phones_list: list[str] = []
    seen_phones: set[str] = set()
    for match in _INDIAN_PHONE_RE.finditer(digit_normalized):
        digits = re.sub(r"\D", "", match.group(1))[-10:]
        if len(digits) == 10 and digits not in seen_phones:
            seen_phones.add(digits)
            phones_list.append(f"+91{digits}")

    upi_list: list[str] = []
    seen_upis: set[str] = set()
    for match in _UPI_RE.finditer(normalized):
        upi = match.group(1).lower()
        if upi not in seen_upis:
            seen_upis.add(upi)
            upi_list.append(upi)

    amounts = tuple(
        dict.fromkeys(m.group(0).strip() for m in _AMOUNT_RE.finditer(digit_normalized))
    )

    brands = tuple(brand for brand in _BRANDS if re.search(rf"\b{re.escape(brand)}\b", lowered))

    urgency = tuple(phrase for phrase in _URGENCY_PHRASES if phrase in lowered)

    indicators: list[ExtractedIndicator] = []
    for url in urls:
        indicators.append(
            ExtractedIndicator(type="url", raw_value=url.lower(), masked_value=mask_url(url))
        )
    for domain in domains:
        indicators.append(ExtractedIndicator(type="domain", raw_value=domain, masked_value=domain))
    for phone in phones_list:
        indicators.append(
            ExtractedIndicator(type="phone", raw_value=phone, masked_value=mask_phone(phone))
        )
    for upi in upi_list:
        indicators.append(ExtractedIndicator(type="upi", raw_value=upi, masked_value=mask_upi(upi)))
    for brand in brands:
        indicators.append(
            ExtractedIndicator(type="brand", raw_value=brand, masked_value=brand.upper())
        )

    return NormalizedInput(
        raw_length=len(raw_text),
        normalized_text=normalized,
        lowercased_text=lowered,
        urls=urls,
        domains=domains,
        phones=tuple(phones_list),
        upi_ids=tuple(upi_list),
        amounts=amounts,
        brands=brands,
        urgency_phrases=urgency,
        indicators=tuple(indicators),
    )
