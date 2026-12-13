import pytest
from app.domain.normalizer import (
    mask_phone,
    mask_upi,
    mask_url,
    normalize_and_extract,
    normalize_text,
)

pytestmark = pytest.mark.unit


def test_normalize_strips_invisible_chars_and_deobfuscates_url() -> None:
    raw = "Update\u200b KYC at hxxps://sbi-alert[.]xyz\u202e   immediately"
    cleaned = normalize_text(raw)
    assert "\u200b" not in cleaned
    assert "\u202e" not in cleaned
    assert "https://sbi-alert.xyz" in cleaned
    assert "  " not in cleaned


def test_extracts_indian_phones_upi_amounts_brands_and_urgency() -> None:
    raw = (
        "SBI Alert: Rs 4,500 pending. Call +91 98765-43210 or pay to "
        "scammer@okaxis within 24 hours. Email help@gmail.com."
    )
    parsed = normalize_and_extract(raw)

    assert parsed.phones == ("+919876543210",)
    assert parsed.upi_ids == ("scammer@okaxis",)
    assert "help@gmail.com" not in parsed.upi_ids
    assert "sbi" in parsed.brands
    assert "within 24 hours" in parsed.urgency_phrases
    assert any("4,500" in amt for amt in parsed.amounts)


def test_masking_hides_pii_and_query_params() -> None:
    assert mask_phone("+919876543210") == "+91******3210"
    assert mask_upi("fraudster@ybl") == "fr***@ybl"
    assert mask_url("https://phish.in/kyc?token=secret123#frag") == "phish.in/kyc"


def test_normalizes_hinglish_in_place_devanagari_digits_spaced_dots_and_bare_shorteners() -> None:
    raw = (
        "Aapka SBI khaata aaj khatam ho jaega. "
        "Call +९१ ९८७ ६५४ ३२१० or open bit.ly/sbi-kyc and hdfc-alert [.] xyz"
    )
    parsed = normalize_and_extract(raw)
    assert "khata" in parsed.lowercased_text
    assert "band" in parsed.lowercased_text
    assert "jayega" in parsed.lowercased_text
    assert parsed.phones == ("+919876543210",)
    assert "bit.ly/sbi-kyc" in parsed.urls
    assert "hdfc-alert.xyz" in parsed.urls
