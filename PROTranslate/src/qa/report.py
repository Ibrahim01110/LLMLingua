"""
TranslateProject - QA Report Manager
=====================================
Manages the qa_report.json file with translation metrics and quality checks.
Supports both PPTX and PDF formats with strategy-specific reporting.
"""

import json
from datetime import datetime
from pathlib import Path
from typing import Optional, Any
from dataclasses import dataclass, field, asdict

from ..formats.pptx.writer import WriteResult, OverflowEvent
from ..utils.invariants import InvariantCheckResult


@dataclass
class ReportMetadata:
    """Metadata section of QA report."""
    report_version: str = "1.0.0"
    generated_at: Optional[str] = None
    project_version: Optional[str] = None
    input_file: Optional[str] = None
    output_file: Optional[str] = None
    source_language: Optional[str] = None
    target_language: Optional[str] = None
    output_mode: Optional[str] = None
    processing_time_seconds: Optional[float] = None
    phase: str = "phase1"
    format: str = "pptx"


@dataclass
class RouterDecisions:
    """Router decisions section (for future phases)."""
    total_pages: int = 0
    strict_preserve_count: int = 0
    semantic_rebuild_count: int = 0
    decisions: list[dict] = field(default_factory=list)


@dataclass
class Counts:
    """Counts section of QA report."""
    total_slides: int = 0
    total_text_blocks: int = 0
    translated_blocks: int = 0
    skipped_blocks: int = 0
    tables_processed: int = 0
    images_processed: int = 0
    charts_processed: int = 0
    equations_processed: int = 0


@dataclass
class OverflowSummary:
    """Overflow section of QA report."""
    detected: bool = False
    count: int = 0
    slides_affected: list[int] = field(default_factory=list)
    fallback_applied: list[str] = field(default_factory=list)
    details: list[dict] = field(default_factory=list)


@dataclass
class NumericChecks:
    """Numeric/invariant checks section."""
    total_numbers: int = 0
    preserved_count: int = 0
    altered_count: int = 0
    altered_details: list[dict] = field(default_factory=list)


@dataclass
class OCRSummary:
    """OCR summary section (for future phases)."""
    enabled: bool = False
    engine: Optional[str] = None
    images_processed: int = 0
    text_extracted: int = 0
    confidence_avg: Optional[float] = None
    low_confidence_count: int = 0


@dataclass
class TableSummary:
    """Table summary section."""
    detected: int = 0
    translated: int = 0
    method: Optional[str] = None
    warnings: list[str] = field(default_factory=list)


@dataclass
class ImageSummary:
    """Image summary section."""
    detected: int = 0
    captions_added: int = 0
    resized_count: int = 0
    warnings: list[str] = field(default_factory=list)


@dataclass
class PDFClassifierInfo:
    """PDF classifier information for QA report."""
    is_scanned: bool = False
    is_slide_like: bool = False
    signals: dict = field(default_factory=dict)
    confidence_notes: list[str] = field(default_factory=list)


@dataclass
class PDFStrategyInfo:
    """PDF strategy selection information for QA report."""
    selected_strategy: Optional[str] = None
    strategy_reason: Optional[str] = None
    original_request: Optional[str] = None
    fallback_used: bool = False


@dataclass
class PDFExtractionStats:
    """PDF extraction statistics for QA report."""
    pages: int = 0
    blocks: int = 0
    text_blocks: int = 0
    text_chars: int = 0
    images_detected: int = 0


@dataclass
class PDFSummary:
    """Complete PDF processing summary for QA report."""
    classifier: PDFClassifierInfo = field(default_factory=PDFClassifierInfo)
    strategy: PDFStrategyInfo = field(default_factory=PDFStrategyInfo)
    extraction_stats: PDFExtractionStats = field(default_factory=PDFExtractionStats)
    conversion_warnings: list[str] = field(default_factory=list)
    fallbacks_used: list[str] = field(default_factory=list)
    write_result: dict = field(default_factory=dict)


@dataclass
class QAReport:
    """Complete QA report structure."""
    metadata: ReportMetadata = field(default_factory=ReportMetadata)
    router_decisions: RouterDecisions = field(default_factory=RouterDecisions)
    counts: Counts = field(default_factory=Counts)
    overflow: OverflowSummary = field(default_factory=OverflowSummary)
    numeric_checks: NumericChecks = field(default_factory=NumericChecks)
    ocr_summary: OCRSummary = field(default_factory=OCRSummary)
    table_summary: TableSummary = field(default_factory=TableSummary)
    image_summary: ImageSummary = field(default_factory=ImageSummary)
    pdf_summary: Optional[PDFSummary] = None  # Only populated for PDF processing
    warnings: list[str] = field(default_factory=list)
    fallbacks: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    
    def to_dict(self) -> dict:
        """Convert report to dictionary."""
        result = {
            "metadata": asdict(self.metadata),
            "router_decisions": asdict(self.router_decisions),
            "counts": asdict(self.counts),
            "overflow": asdict(self.overflow),
            "numeric_checks": asdict(self.numeric_checks),
            "ocr_summary": asdict(self.ocr_summary),
            "table_summary": asdict(self.table_summary),
            "image_summary": asdict(self.image_summary),
            "warnings": self.warnings,
            "fallbacks": self.fallbacks,
            "errors": self.errors
        }
        
        # Add PDF summary if present
        if self.pdf_summary:
            result["pdf_summary"] = {
                "classifier": asdict(self.pdf_summary.classifier),
                "strategy": asdict(self.pdf_summary.strategy),
                "extraction_stats": asdict(self.pdf_summary.extraction_stats),
                "conversion_warnings": self.pdf_summary.conversion_warnings,
                "fallbacks_used": self.pdf_summary.fallbacks_used,
                "write_result": self.pdf_summary.write_result,
            }
        
        return result
    
    def to_json(self, indent: int = 2) -> str:
        """Convert report to JSON string."""
        return json.dumps(self.to_dict(), indent=indent, ensure_ascii=False)


class QAReportManager:
    """
    Manages QA report generation and persistence.
    
    Updates outputs/qa_report.json with translation metrics.
    """
    
    DEFAULT_PATH = Path("outputs/qa_report.json")
    
    def __init__(self, report_path: Optional[Path] = None):
        """
        Initialize the report manager.
        
        Args:
            report_path: Path to qa_report.json (default: outputs/qa_report.json)
        """
        self.report_path = report_path or self.DEFAULT_PATH
        self.report = QAReport()
        self._start_time: Optional[datetime] = None
    
    def start_processing(
        self,
        input_file: str,
        output_file: str,
        direction: str,
        mode: str,
        format_type: str = "pptx"
    ):
        """
        Start processing and initialize report metadata.
        
        Args:
            input_file: Path to input file
            output_file: Path to output file
            direction: Translation direction (en2ar or ar2en)
            mode: Output mode (bilingual or target-only)
            format_type: File format being processed
        """
        self._start_time = datetime.now()
        
        # Set source/target languages based on direction
        if direction == "en2ar":
            source_lang = "en"
            target_lang = "ar"
        else:
            source_lang = "ar"
            target_lang = "en"
        
        self.report.metadata = ReportMetadata(
            generated_at=self._start_time.isoformat(),
            input_file=input_file,
            output_file=output_file,
            source_language=source_lang,
            target_language=target_lang,
            output_mode=mode,
            phase="phase1",
            format=format_type
        )
    
    def update_from_write_result(self, result: WriteResult):
        """
        Update report from a WriteResult.
        
        Args:
            result: WriteResult from PPTX writer
        """
        # Update counts
        self.report.counts.total_slides = result.slides_processed
        self.report.counts.translated_blocks = result.blocks_translated
        
        # Update overflow information
        if result.overflow_events:
            self.report.overflow.detected = True
            self.report.overflow.count = len(result.overflow_events)
            
            slides_affected = set()
            fallbacks_used = set()
            
            for event in result.overflow_events:
                slides_affected.add(event.slide_index)
                fallbacks_used.add(event.fallback_used)
                self.report.overflow.details.append({
                    "slide": event.slide_index,
                    "shape_id": event.shape_id,
                    "fallback": event.fallback_used,
                    "details": event.details
                })
            
            self.report.overflow.slides_affected = sorted(slides_affected)
            self.report.overflow.fallback_applied = sorted(fallbacks_used)
        
        # Update invariant checks
        total_invariants = 0
        preserved = 0
        altered = 0
        
        for check in result.invariant_checks:
            total_invariants += check.total_invariants
            preserved += check.preserved_count
            altered += check.altered_count
            
            if check.altered_invariants:
                for alt in check.altered_invariants:
                    self.report.numeric_checks.altered_details.append(alt)
        
        self.report.numeric_checks.total_numbers = total_invariants
        self.report.numeric_checks.preserved_count = preserved
        self.report.numeric_checks.altered_count = altered
        
        # Update warnings and errors
        self.report.warnings.extend(result.warnings)
        self.report.errors.extend(result.errors)
        
        # Update fallbacks list
        for event in result.overflow_events:
            self.report.fallbacks.append(
                f"Slide {event.slide_index}: {event.fallback_used} - {event.details}"
            )
    
    def set_text_block_count(self, total: int, translated: int, skipped: int = 0):
        """Set text block counts."""
        self.report.counts.total_text_blocks = total
        self.report.counts.translated_blocks = translated
        self.report.counts.skipped_blocks = skipped
    
    def add_warning(self, warning: str):
        """Add a warning to the report."""
        self.report.warnings.append(warning)
    
    def add_error(self, error: str):
        """Add an error to the report."""
        self.report.errors.append(error)
    
    def init_pdf_summary(self):
        """Initialize PDF summary section."""
        self.report.pdf_summary = PDFSummary()
    
    def update_pdf_classifier(
        self,
        is_scanned: bool,
        is_slide_like: bool,
        signals: dict,
        confidence_notes: list[str]
    ):
        """
        Update PDF classifier information.
        
        Args:
            is_scanned: Whether PDF is detected as scanned
            is_slide_like: Whether PDF is detected as slide-like
            signals: Raw classifier signals
            confidence_notes: Confidence notes from classifier
        """
        if not self.report.pdf_summary:
            self.init_pdf_summary()
        
        self.report.pdf_summary.classifier = PDFClassifierInfo(
            is_scanned=is_scanned,
            is_slide_like=is_slide_like,
            signals=signals,
            confidence_notes=confidence_notes
        )
    
    def update_pdf_strategy(
        self,
        selected_strategy: str,
        strategy_reason: str,
        original_request: Optional[str] = None,
        fallback_used: bool = False
    ):
        """
        Update PDF strategy selection information.
        
        Args:
            selected_strategy: The strategy that was selected
            strategy_reason: Reason for selection
            original_request: Original user request (if different)
            fallback_used: Whether a fallback was used
        """
        if not self.report.pdf_summary:
            self.init_pdf_summary()
        
        self.report.pdf_summary.strategy = PDFStrategyInfo(
            selected_strategy=selected_strategy,
            strategy_reason=strategy_reason,
            original_request=original_request,
            fallback_used=fallback_used
        )
    
    def update_pdf_extraction_stats(
        self,
        pages: int,
        blocks: int,
        text_blocks: int,
        text_chars: int,
        images_detected: int
    ):
        """
        Update PDF extraction statistics.
        
        Args:
            pages: Number of pages
            blocks: Total number of blocks
            text_blocks: Number of text blocks
            text_chars: Total text characters
            images_detected: Number of images detected
        """
        if not self.report.pdf_summary:
            self.init_pdf_summary()
        
        self.report.pdf_summary.extraction_stats = PDFExtractionStats(
            pages=pages,
            blocks=blocks,
            text_blocks=text_blocks,
            text_chars=text_chars,
            images_detected=images_detected
        )
    
    def add_pdf_conversion_warning(self, warning: str):
        """Add a PDF conversion warning."""
        if not self.report.pdf_summary:
            self.init_pdf_summary()
        
        self.report.pdf_summary.conversion_warnings.append(warning)
    
    def add_pdf_fallback(self, fallback: str):
        """Add a PDF fallback used."""
        if not self.report.pdf_summary:
            self.init_pdf_summary()
        
        self.report.pdf_summary.fallbacks_used.append(fallback)
    
    def set_pdf_write_result(self, write_result: dict):
        """Set the PDF write result."""
        if not self.report.pdf_summary:
            self.init_pdf_summary()

        self.report.pdf_summary.write_result = write_result

    def update_table_summary(
        self,
        detected: int,
        translated: int,
        method: Optional[str] = None,
        warnings: Optional[list[str]] = None
    ):
        """
        Update table processing summary.

        Args:
            detected: Number of tables detected
            translated: Number of tables translated
            method: Extraction method used
            warnings: List of warnings
        """
        self.report.table_summary = TableSummary(
            detected=detected,
            translated=translated,
            method=method,
            warnings=warnings or []
        )

    def update_image_summary(
        self,
        detected: int,
        captions_added: int,
        resized_count: int = 0,
        warnings: Optional[list[str]] = None
    ):
        """
        Update image processing summary.

        Args:
            detected: Number of images detected
            captions_added: Number of captions added
            resized_count: Number of images resized
            warnings: List of warnings
        """
        self.report.image_summary = ImageSummary(
            detected=detected,
            captions_added=captions_added,
            resized_count=resized_count,
            warnings=warnings or []
        )
    
    def finalize(self):
        """Finalize the report with processing time."""
        if self._start_time:
            elapsed = (datetime.now() - self._start_time).total_seconds()
            self.report.metadata.processing_time_seconds = round(elapsed, 3)
    
    def save(self):
        """Save the report to file."""
        self.report_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(self.report_path, 'w', encoding='utf-8') as f:
            f.write(self.report.to_json())
    
    def load(self) -> Optional[QAReport]:
        """Load existing report from file."""
        if not self.report_path.exists():
            return None
        
        try:
            with open(self.report_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            # Reconstruct report from dict
            report = QAReport()
            
            if 'metadata' in data:
                report.metadata = ReportMetadata(**data['metadata'])
            if 'counts' in data:
                report.counts = Counts(**data['counts'])
            if 'overflow' in data:
                report.overflow = OverflowSummary(**data['overflow'])
            if 'numeric_checks' in data:
                report.numeric_checks = NumericChecks(**data['numeric_checks'])
            
            report.warnings = data.get('warnings', [])
            report.fallbacks = data.get('fallbacks', [])
            report.errors = data.get('errors', [])
            
            # Load PDF summary if present
            if 'pdf_summary' in data:
                pdf_data = data['pdf_summary']
                report.pdf_summary = PDFSummary(
                    classifier=PDFClassifierInfo(**pdf_data.get('classifier', {})),
                    strategy=PDFStrategyInfo(**pdf_data.get('strategy', {})),
                    extraction_stats=PDFExtractionStats(**pdf_data.get('extraction_stats', {})),
                    conversion_warnings=pdf_data.get('conversion_warnings', []),
                    fallbacks_used=pdf_data.get('fallbacks_used', []),
                    write_result=pdf_data.get('write_result', {})
                )
            
            return report
            
        except Exception:
            return None


def create_report_manager(report_path: Optional[str] = None) -> QAReportManager:
    """
    Create a QA report manager.
    
    Args:
        report_path: Optional custom path for report file
        
    Returns:
        QAReportManager instance
    """
    path = Path(report_path) if report_path else None
    return QAReportManager(path)
