"""
TranslateProject
=================
A production-grade, academically specialized document translation system.

Phase 1: PPTX Text MVP
- EN→AR and AR→EN translation
- Bilingual and target-only modes
- Arabic RTL support
- Overflow handling
- Invariant preservation
"""

__version__ = "0.1.0"
__phase__ = "Phase 1 - PPTX Text MVP"

from .core import get_translator, TranslationDirection
from .formats.pptx import parse_pptx, write_pptx, OutputMode
from .qa import create_report_manager

__all__ = [
    "__version__",
    "__phase__",
    "get_translator",
    "TranslationDirection",
    "parse_pptx",
    "write_pptx",
    "OutputMode",
    "create_report_manager"
]
