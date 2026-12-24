"""Text normalisation shared by search and duplicate detection."""

_ASCII = str.maketrans("ıİşŞğĞüÜöÖçÇ", "iissgguuoocc")


def fold(text: str) -> str:
    """Lowercase and strip Turkish diacritics, so 'AÇIKLAMA' and 'açıklama' compare equal."""
    return " ".join(text.translate(_ASCII).lower().split())
