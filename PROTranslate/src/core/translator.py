"""
TranslateProject - Core Translator Module
==========================================
Provides translation functionality with MockTranslator for testing
and future integration with real translation APIs.
"""

import re
from abc import ABC, abstractmethod
from typing import Optional
from enum import Enum


class TranslationDirection(Enum):
    """Translation direction enumeration."""
    EN2AR = "en2ar"
    AR2EN = "ar2en"


class BaseTranslator(ABC):
    """Abstract base class for translators."""
    
    @abstractmethod
    def translate(self, text: str, direction: TranslationDirection) -> str:
        """
        Translate text in the specified direction.
        
        Args:
            text: Source text to translate
            direction: Translation direction (EN2AR or AR2EN)
            
        Returns:
            Translated text
        """
        pass
    
    @abstractmethod
    def get_name(self) -> str:
        """Return the name of the translator."""
        pass


class MockTranslator(BaseTranslator):
    """
    Mock translator for testing purposes.
    
    Simulates translation by:
    - EN→AR: Wraps text with Arabic markers
    - AR→EN: Wraps text with English markers
    
    Preserves invariants: numbers, URLs, citations, symbols, etc.
    """
    
    # Combined pattern for all invariants - order matters (more specific first)
    # Using a single pattern with alternation to avoid overlapping matches
    INVARIANT_PATTERN = re.compile(
        r'('
        r'https?://[^\s<>"{}|\\^`\[\]]+'  # URLs (most specific, match first)
        r'|\[[^\]]+\]'  # Citations like [1], [Smith2020]
        r'|\$[^$]+\$'  # LaTeX inline math
        r'|\\[a-zA-Z]+\{[^}]*\}'  # LaTeX commands
        r'|`[^`]+`'  # Code snippets
        r'|\d+(?:\.\d+)?%'  # Percentages (must have %)
        r'|\d+(?:\.\d+)?(?:°[CF]?)?'  # Numbers with optional degrees
        r'|[α-ωΑ-Ω]'  # Greek letters
        r'|[≥≤→←↔±∞∑∏∫√∂∇≈≠≡∈∉⊂⊃∪∩×÷·°′″]'  # Math symbols
        r'|[A-Z_][A-Z0-9_]{2,}'  # Constants/variables like MAX_VALUE
        r')'
    )
    
    def __init__(self):
        pass
    
    def _extract_invariants(self, text: str) -> tuple[str, list[tuple[str, str]]]:
        """
        Extract invariants from text and replace with placeholders.
        
        Returns:
            Tuple of (text with placeholders, list of (placeholder, original))
        """
        invariants = []
        result = text
        counter = 0
        
        # Find all matches
        matches = list(self.INVARIANT_PATTERN.finditer(result))
        
        # Process in reverse order to maintain positions
        for match in reversed(matches):
            original = match.group(0)
            placeholder = f"__INV_{counter}__"
            # Replace at exact position
            result = result[:match.start()] + placeholder + result[match.end():]
            invariants.insert(0, (placeholder, original))  # Insert at beginning to maintain order
            counter += 1
        
        return result, invariants
    
    def translate(self, text: str, direction: TranslationDirection) -> str:
        """
        Mock translate text.
        
        For EN→AR: Adds Arabic prefix/suffix markers
        For AR→EN: Adds English prefix/suffix markers
        
        Preserves all invariants (numbers, URLs, etc.)
        """
        if not text or not text.strip():
            return text
        
        # Extract invariants and get placeholders
        processed_text, invariants = self._extract_invariants(text)
        
        # Add translation markers
        if direction == TranslationDirection.EN2AR:
            translated = f"[AR]{processed_text}[/AR]"
        else:
            translated = f"[EN]{processed_text}[/EN]"
        
        # Restore invariants by replacing placeholders with original values
        for placeholder, original in invariants:
            translated = translated.replace(placeholder, original)
        
        return translated
    
    def get_name(self) -> str:
        return "MockTranslator"


def get_translator(translator_type: str = "mock") -> BaseTranslator:
    """
    Factory function to get a translator instance.
    
    Args:
        translator_type: Type of translator ("mock" for now)
        
    Returns:
        Translator instance
    """
    if translator_type == "mock":
        return MockTranslator()
    else:
        raise ValueError(f"Unknown translator type: {translator_type}")
