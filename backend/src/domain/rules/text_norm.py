"""Pure Vietnamese text and ISBN normalization helpers."""
import re
import unicodedata


def normalize_text(text: str) -> str:
    if not text:
        return ""
    cleaned = text.replace("đ", "d").replace("Đ", "D")
    nfkd = unicodedata.normalize("NFKD", cleaned)
    ascii_text = "".join(ch for ch in nfkd if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", ascii_text.lower()).strip()


def normalize_isbn(isbn: str) -> str:
    if not isbn:
        return ""
    return re.sub(r"[^0-9xX]", "", isbn).lower()


def tokenize(text: str) -> list[str]:
    norm = normalize_text(text)
    return [tok for tok in re.split(r"[^a-z0-9]+", norm) if len(tok) >= 2]
