"""
TranslateProject - Core Module
===============================
Core translation functionality.
"""

from .translator import (
    BaseTranslator,
    MockTranslator,
    TranslationDirection,
    get_translator
)

__all__ = [
    "BaseTranslator",
    "MockTranslator", 
    "TranslationDirection",
    "get_translator"
]
