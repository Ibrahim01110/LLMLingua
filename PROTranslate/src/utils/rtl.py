"""
TranslateProject - RTL (Right-to-Left) Utilities
=================================================
Handles Arabic text reshaping and bidirectional text support.
"""

import arabic_reshaper
from bidi.algorithm import get_display
from typing import Optional
import re


def reshape_arabic(text: str) -> str:
    """
    Reshape Arabic text for proper display.
    
    Arabic characters need to be reshaped to connect properly
    when rendered in environments that don't support Arabic natively.
    
    Args:
        text: Text potentially containing Arabic characters
        
    Returns:
        Reshaped text with proper Arabic character connections
    """
    if not text:
        return text
    
    try:
        reshaped = arabic_reshaper.reshape(text)
        return reshaped
    except Exception:
        # If reshaping fails, return original text
        return text


def apply_bidi(text: str) -> str:
    """
    Apply bidirectional algorithm for proper RTL display.
    
    This reorders characters for visual display in LTR contexts,
    ensuring Arabic text appears correctly from right to left.
    
    Args:
        text: Text to apply bidi algorithm to
        
    Returns:
        Text with proper bidirectional ordering
    """
    if not text:
        return text
    
    try:
        return get_display(text)
    except Exception:
        # If bidi fails, return original text
        return text


def process_arabic_text(text: str, reshape: bool = True, bidi: bool = True) -> str:
    """
    Full Arabic text processing pipeline.
    
    Applies reshaping and bidi algorithm for proper Arabic display.
    
    Args:
        text: Text to process
        reshape: Whether to apply Arabic reshaping
        bidi: Whether to apply bidirectional algorithm
        
    Returns:
        Processed text ready for display
    """
    if not text:
        return text
    
    result = text
    
    if reshape:
        result = reshape_arabic(result)
    
    if bidi:
        result = apply_bidi(result)
    
    return result


def contains_arabic(text: str) -> bool:
    """
    Check if text contains Arabic characters.
    
    Args:
        text: Text to check
        
    Returns:
        True if text contains Arabic characters
    """
    if not text:
        return False
    
    # Arabic Unicode range: \u0600-\u06FF (Arabic)
    # Extended Arabic: \u0750-\u077F (Arabic Supplement)
    # Arabic Presentation Forms: \uFB50-\uFDFF, \uFE70-\uFEFF
    arabic_pattern = re.compile(r'[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]')
    return bool(arabic_pattern.search(text))


def contains_english(text: str) -> bool:
    """
    Check if text contains English/Latin characters.
    
    Args:
        text: Text to check
        
    Returns:
        True if text contains English characters
    """
    if not text:
        return False
    
    # Basic Latin letters
    english_pattern = re.compile(r'[a-zA-Z]')
    return bool(english_pattern.search(text))


def is_mixed_content(text: str) -> bool:
    """
    Check if text contains both Arabic and English.
    
    Args:
        text: Text to check
        
    Returns:
        True if text contains both Arabic and English
    """
    return contains_arabic(text) and contains_english(text)


def get_text_direction(text: str) -> str:
    """
    Determine the primary text direction.
    
    Args:
        text: Text to analyze
        
    Returns:
        "rtl" for Arabic-primary, "ltr" for English-primary, "mixed" for mixed
    """
    if not text:
        return "ltr"
    
    arabic_count = len(re.findall(r'[\u0600-\u06FF]', text))
    latin_count = len(re.findall(r'[a-zA-Z]', text))
    
    if arabic_count > latin_count:
        return "rtl"
    elif latin_count > arabic_count:
        return "ltr"
    elif arabic_count > 0:
        return "mixed"
    else:
        return "ltr"


def prepare_for_pptx(text: str, target_is_arabic: bool) -> str:
    """
    Prepare text for insertion into PPTX.
    
    For Arabic target text, applies reshaping but NOT bidi,
    as PowerPoint handles bidi internally when the font supports it.
    
    Args:
        text: Text to prepare
        target_is_arabic: Whether the target language is Arabic
        
    Returns:
        Text prepared for PPTX insertion
    """
    if not text:
        return text
    
    if target_is_arabic and contains_arabic(text):
        # Only reshape, let PowerPoint handle bidi
        return reshape_arabic(text)
    
    return text
