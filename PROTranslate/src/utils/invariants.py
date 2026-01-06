"""
TranslateProject - Invariants Checker
======================================
Ensures that numbers, symbols, URLs, citations, and other
invariants are preserved during translation.
"""

import re
from typing import NamedTuple
from dataclasses import dataclass, field


@dataclass
class InvariantCheckResult:
    """Result of invariant checking between source and translated text."""
    source_text: str
    translated_text: str
    total_invariants: int = 0
    preserved_count: int = 0
    altered_count: int = 0
    missing_invariants: list[str] = field(default_factory=list)
    altered_invariants: list[dict] = field(default_factory=list)
    
    @property
    def is_valid(self) -> bool:
        """Check if all invariants are preserved."""
        return self.altered_count == 0 and len(self.missing_invariants) == 0
    
    @property
    def preservation_rate(self) -> float:
        """Calculate preservation rate as percentage."""
        if self.total_invariants == 0:
            return 100.0
        return (self.preserved_count / self.total_invariants) * 100


class InvariantsChecker:
    """
    Checks that invariants are preserved between source and translated text.
    
    Invariants include:
    - Numbers (integers, decimals, percentages)
    - URLs
    - Citations [1], [Smith2020]
    - Greek letters (α, β, γ, etc.)
    - Mathematical symbols (≥, ≤, →, etc.)
    - LaTeX/math expressions
    - Code snippets
    - Scientific notation
    - Variable names (UPPER_CASE constants)
    """
    
    # Pattern definitions with names
    PATTERNS = {
        'numbers': r'\d+(?:\.\d+)?(?:%|°|℃|℉)?',
        'urls': r'https?://[^\s<>"{}|\\^`\[\]]+',
        'citations': r'\[[^\]]+\]',
        'greek_letters': r'[α-ωΑ-Ωαβγδεζηθικλμνξοπρστυφχψω]',
        'math_symbols': r'[≥≤→←↔±∞∑∏∫√∂∇≈≠≡∈∉⊂⊃∪∩×÷·°′″]',
        'latex_inline': r'\$[^$]+\$',
        'latex_commands': r'\\[a-zA-Z]+(?:\{[^}]*\})?',
        'code_snippets': r'`[^`]+`',
        'scientific_notation': r'\d+(?:\.\d+)?[eE][+-]?\d+',
        'constants': r'\b[A-Z][A-Z0-9_]{2,}\b',
        'units': r'\b\d+\s*(?:kg|g|mg|km|m|cm|mm|L|mL|Hz|kHz|MHz|GHz|V|mV|A|mA|W|kW|MW|Ω|F|H|Pa|bar|atm|mol|cd|K|°C|°F)\b',
    }
    
    def __init__(self):
        self._compiled_patterns = {
            name: re.compile(pattern, re.IGNORECASE if name == 'units' else 0)
            for name, pattern in self.PATTERNS.items()
        }
    
    def extract_invariants(self, text: str) -> dict[str, list[str]]:
        """
        Extract all invariants from text.
        
        Args:
            text: Text to extract invariants from
            
        Returns:
            Dictionary mapping invariant type to list of found invariants
        """
        if not text:
            return {}
        
        results = {}
        for name, pattern in self._compiled_patterns.items():
            matches = pattern.findall(text)
            if matches:
                results[name] = matches
        
        return results
    
    def check_preservation(self, source: str, translated: str) -> InvariantCheckResult:
        """
        Check if invariants from source are preserved in translated text.
        
        Args:
            source: Original source text
            translated: Translated text
            
        Returns:
            InvariantCheckResult with detailed preservation information
        """
        result = InvariantCheckResult(
            source_text=source,
            translated_text=translated
        )
        
        if not source:
            return result
        
        source_invariants = self.extract_invariants(source)
        translated_invariants = self.extract_invariants(translated)
        
        # Flatten all source invariants
        all_source = []
        for inv_type, items in source_invariants.items():
            for item in items:
                all_source.append((inv_type, item))
        
        result.total_invariants = len(all_source)
        
        # Check each source invariant
        for inv_type, item in all_source:
            # Check if item exists in translated text
            if item in translated:
                result.preserved_count += 1
            else:
                # Check if it's in the extracted invariants (might be formatted differently)
                translated_items = translated_invariants.get(inv_type, [])
                if item in translated_items:
                    result.preserved_count += 1
                else:
                    result.missing_invariants.append(item)
                    result.altered_count += 1
                    result.altered_invariants.append({
                        'type': inv_type,
                        'original': item,
                        'status': 'missing'
                    })
        
        return result
    
    def get_numbers(self, text: str) -> list[str]:
        """Extract all numbers from text."""
        if not text:
            return []
        return self._compiled_patterns['numbers'].findall(text)
    
    def get_urls(self, text: str) -> list[str]:
        """Extract all URLs from text."""
        if not text:
            return []
        return self._compiled_patterns['urls'].findall(text)
    
    def get_citations(self, text: str) -> list[str]:
        """Extract all citations from text."""
        if not text:
            return []
        return self._compiled_patterns['citations'].findall(text)


# Global instance for convenience
_checker = InvariantsChecker()


def check_invariants(source: str, translated: str) -> InvariantCheckResult:
    """
    Convenience function to check invariant preservation.
    
    Args:
        source: Original source text
        translated: Translated text
        
    Returns:
        InvariantCheckResult with preservation details
    """
    return _checker.check_preservation(source, translated)


def extract_numbers(text: str) -> list[str]:
    """Extract all numbers from text."""
    return _checker.get_numbers(text)


def extract_invariants(text: str) -> dict[str, list[str]]:
    """Extract all invariants from text."""
    return _checker.extract_invariants(text)
