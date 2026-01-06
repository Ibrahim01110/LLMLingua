"""
TranslateProject - PDF Export Strategies
=========================================
Defines PDF export strategies and the router for automatic selection.
"""

from enum import Enum
from dataclasses import dataclass, field
from typing import Optional

from .classifier import PDFClassifierResult


class PDFStrategy(Enum):
    """PDF export strategy options."""
    AUTO = "auto"
    SAFE = "safe"  # PDF→PDF (page-after-page bilingual or target-only rebuilt)
    REBUILD = "rebuild"  # PDF→PDF (clean rebuild without overlay)
    CONVERT_DOCX = "convert-docx"  # PDF→DOCX
    CONVERT_PPTX = "convert-pptx"  # PDF→PPTX


@dataclass
class StrategyDecision:
    """Result of strategy selection."""
    selected_strategy: PDFStrategy
    reason: str
    warnings: list[str] = field(default_factory=list)
    fallback_used: bool = False
    original_request: Optional[PDFStrategy] = None
    
    def to_dict(self) -> dict:
        """Convert to dictionary for QA report."""
        return {
            "selected_strategy": self.selected_strategy.value,
            "reason": self.reason,
            "warnings": self.warnings,
            "fallback_used": self.fallback_used,
            "original_request": self.original_request.value if self.original_request else None,
        }


class PDFStrategyRouter:
    """
    Routes PDF documents to appropriate export strategies.
    
    AUTO mode selection rules:
    - Scanned PDFs → SAFE (always) + warning about OCR
    - Slide-like PDFs → CONVERT_PPTX when appropriate
    - Text-based documents → SAFE for bilingual fidelity, CONVERT_DOCX for editability
    """
    
    def __init__(self):
        pass
    
    def select_strategy(
        self,
        classifier_result: PDFClassifierResult,
        requested_strategy: PDFStrategy,
        output_mode: str = "bilingual",
        prefer_editability: bool = False
    ) -> StrategyDecision:
        """
        Select the appropriate strategy based on classification and user request.
        
        Args:
            classifier_result: Result from PDF classifier
            requested_strategy: User-requested strategy (may be AUTO)
            output_mode: "bilingual" or "target-only"
            prefer_editability: If True, prefer editable formats when AUTO
            
        Returns:
            StrategyDecision with selected strategy and reasoning
        """
        # If user explicitly requested a strategy (not AUTO), use it
        if requested_strategy != PDFStrategy.AUTO:
            return self._validate_explicit_strategy(
                classifier_result, 
                requested_strategy
            )
        
        # AUTO mode: select based on classification
        return self._auto_select(
            classifier_result, 
            output_mode, 
            prefer_editability
        )
    
    def _validate_explicit_strategy(
        self,
        classifier_result: PDFClassifierResult,
        requested_strategy: PDFStrategy
    ) -> StrategyDecision:
        """
        Validate and potentially warn about explicit strategy selection.
        """
        warnings = []
        
        # Scanned PDF warnings
        if classifier_result.is_scanned:
            if requested_strategy in (PDFStrategy.CONVERT_DOCX, PDFStrategy.CONVERT_PPTX):
                warnings.append(
                    "Scanned PDF detected; OCR not enabled. "
                    "Conversion quality will be limited. "
                    "Consider using 'safe' strategy or enabling OCR."
                )
            elif requested_strategy == PDFStrategy.REBUILD:
                warnings.append(
                    "Scanned PDF detected; rebuild may produce poor results. "
                    "Consider using 'safe' strategy."
                )
        
        # Non-slide-like PDF with PPTX conversion
        if requested_strategy == PDFStrategy.CONVERT_PPTX and not classifier_result.is_slide_like:
            warnings.append(
                "PDF does not appear to be slide-like. "
                "PPTX conversion may result in suboptimal layout. "
                "Consider using 'convert-docx' for document-like PDFs."
            )
        
        # Slide-like PDF with DOCX conversion
        if requested_strategy == PDFStrategy.CONVERT_DOCX and classifier_result.is_slide_like:
            warnings.append(
                "PDF appears to be slide-like. "
                "Consider using 'convert-pptx' for better results."
            )
        
        reason = f"User explicitly requested '{requested_strategy.value}' strategy"
        if warnings:
            reason += f" (with {len(warnings)} warning(s))"
        
        return StrategyDecision(
            selected_strategy=requested_strategy,
            reason=reason,
            warnings=warnings,
            original_request=requested_strategy
        )
    
    def _auto_select(
        self,
        classifier_result: PDFClassifierResult,
        output_mode: str,
        prefer_editability: bool
    ) -> StrategyDecision:
        """
        Automatically select strategy based on PDF classification.
        """
        warnings = []
        
        # Rule 1: Scanned PDFs always use SAFE
        if classifier_result.is_scanned:
            warnings.append(
                "Scanned PDF detected; OCR required for editable conversion. "
                "Using 'safe' strategy for best fidelity."
            )
            return StrategyDecision(
                selected_strategy=PDFStrategy.SAFE,
                reason="AUTO: Scanned PDF detected, using safe strategy",
                warnings=warnings,
                original_request=PDFStrategy.AUTO
            )
        
        # Rule 2: Slide-like PDFs prefer PPTX conversion
        if classifier_result.is_slide_like:
            if prefer_editability:
                return StrategyDecision(
                    selected_strategy=PDFStrategy.CONVERT_PPTX,
                    reason="AUTO: Slide-like PDF detected, converting to PPTX for editability",
                    warnings=warnings,
                    original_request=PDFStrategy.AUTO
                )
            else:
                # For bilingual mode, SAFE is better to preserve layout
                if output_mode == "bilingual":
                    return StrategyDecision(
                        selected_strategy=PDFStrategy.SAFE,
                        reason="AUTO: Slide-like PDF in bilingual mode, using safe for layout fidelity",
                        warnings=warnings,
                        original_request=PDFStrategy.AUTO
                    )
                else:
                    return StrategyDecision(
                        selected_strategy=PDFStrategy.CONVERT_PPTX,
                        reason="AUTO: Slide-like PDF in target-only mode, converting to PPTX",
                        warnings=warnings,
                        original_request=PDFStrategy.AUTO
                    )
        
        # Rule 3: Text-based documents
        if prefer_editability:
            return StrategyDecision(
                selected_strategy=PDFStrategy.CONVERT_DOCX,
                reason="AUTO: Text-based PDF with editability preference, converting to DOCX",
                warnings=warnings,
                original_request=PDFStrategy.AUTO
            )
        
        # Default: SAFE for bilingual fidelity
        return StrategyDecision(
            selected_strategy=PDFStrategy.SAFE,
            reason="AUTO: Text-based PDF, using safe strategy for bilingual fidelity",
            warnings=warnings,
            original_request=PDFStrategy.AUTO
        )
    
    @staticmethod
    def get_expected_extension(strategy: PDFStrategy) -> str:
        """
        Get the expected output file extension for a strategy.
        
        Args:
            strategy: The PDF strategy
            
        Returns:
            Expected file extension (e.g., ".pdf", ".docx", ".pptx")
        """
        if strategy in (PDFStrategy.SAFE, PDFStrategy.REBUILD, PDFStrategy.AUTO):
            return ".pdf"
        elif strategy == PDFStrategy.CONVERT_DOCX:
            return ".docx"
        elif strategy == PDFStrategy.CONVERT_PPTX:
            return ".pptx"
        else:
            return ".pdf"
    
    @staticmethod
    def validate_output_extension(
        strategy: PDFStrategy, 
        output_path: str
    ) -> tuple[bool, str]:
        """
        Validate that output extension matches the strategy.
        
        Args:
            strategy: The PDF strategy
            output_path: The output file path
            
        Returns:
            Tuple of (is_valid, error_message)
        """
        from pathlib import Path
        
        expected_ext = PDFStrategyRouter.get_expected_extension(strategy)
        actual_ext = Path(output_path).suffix.lower()
        
        if actual_ext != expected_ext:
            return False, (
                f"Output extension '{actual_ext}' does not match strategy '{strategy.value}'. "
                f"Expected extension: '{expected_ext}'"
            )
        
        return True, ""


def select_pdf_strategy(
    classifier_result: PDFClassifierResult,
    requested_strategy: PDFStrategy,
    output_mode: str = "bilingual",
    prefer_editability: bool = False
) -> StrategyDecision:
    """
    Convenience function to select PDF strategy.
    
    Args:
        classifier_result: Result from PDF classifier
        requested_strategy: User-requested strategy
        output_mode: "bilingual" or "target-only"
        prefer_editability: If True, prefer editable formats when AUTO
        
    Returns:
        StrategyDecision with selected strategy and reasoning
    """
    router = PDFStrategyRouter()
    return router.select_strategy(
        classifier_result, 
        requested_strategy, 
        output_mode, 
        prefer_editability
    )
