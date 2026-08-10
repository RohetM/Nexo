from typing import Union

try:
    from rapidfuzz import fuzz
    HAS_RAPIDFUZZ = True
except ImportError:
    HAS_RAPIDFUZZ = False


def calculate_text_similarity(s1: str, s2: str) -> float:
    """Calculate normalized similarity between two strings (0.0 to 1.0)."""
    if not s1 or not s2:
        return 0.0
    
    s1_norm = s1.lower().strip()
    s2_norm = s2.lower().strip()
    
    if s1_norm == s2_norm:
        return 1.0

    if HAS_RAPIDFUZZ:
        # Combination of partial ratio and token sort ratio
        ratio = fuzz.ratio(s1_norm, s2_norm)
        token_sort = fuzz.token_sort_ratio(s1_norm, s2_norm)
        score = max(ratio, token_sort) / 100.0
        return round(score, 4)
    else:
        # Fallback simple token overlap
        t1 = set(s1_norm.split())
        t2 = set(s2_norm.split())
        if not t1 or not t2:
            return 0.0
        overlap = len(t1 & t2) / max(len(t1), len(t2))
        return round(overlap, 4)
