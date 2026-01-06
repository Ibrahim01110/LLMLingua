"""
TranslateProject - Utilities Module
====================================
Utility functions for RTL handling and invariant checking.
"""

from .rtl import (
    reshape_arabic,
    apply_bidi,
    process_arabic_text,
    contains_arabic,
    contains_english,
    is_mixed_content,
    get_text_direction,
    prepare_for_pptx
)

from .invariants import (
    InvariantsChecker,
    InvariantCheckResult,
    check_invariants,
    extract_numbers,
    extract_invariants
)

__all__ = [
    # RTL utilities
    "reshape_arabic",
    "apply_bidi",
    "process_arabic_text",
    "contains_arabic",
    "contains_english",
    "is_mixed_content",
    "get_text_direction",
    "prepare_for_pptx",
    # Invariants
    "InvariantsChecker",
    "InvariantCheckResult",
    "check_invariants",
    "extract_numbers",
    "extract_invariants"
]
