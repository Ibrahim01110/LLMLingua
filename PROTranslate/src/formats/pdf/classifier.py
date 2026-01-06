"""
TranslateProject - PDF Document Classifier
==========================================
Classifies PDF documents to determine optimal export strategy.
Provides heuristics for:
- Scanned vs text-based detection
- Slide-like vs document-like detection
"""

from dataclasses import dataclass, field
from typing import Optional, List, Union
from pathlib import Path

import fitz  # PyMuPDF


@dataclass
class ClassifierSignals:
    """Raw signals from PDF analysis for explainability."""
    # Text extraction signals
    total_pages: int = 0
    total_text_chars: int = 0
    avg_chars_per_page: float = 0.0
    pages_with_text: int = 0
    text_coverage_ratio: float = 0.0  # pages with text / total pages
    
    # Image signals
    total_images: int = 0
    avg_images_per_page: float = 0.0
    pages_with_large_images: int = 0  # Images covering >50% of page
    image_coverage_ratio: float = 0.0  # pages with large images / total pages
    
    # Layout signals
    avg_page_width: float = 0.0
    avg_page_height: float = 0.0
    avg_aspect_ratio: float = 0.0  # width/height
    is_landscape_dominant: bool = False
    
    # Word density signals
    avg_words_per_page: float = 0.0
    avg_blocks_per_page: float = 0.0
    
    # Title detection signals
    pages_with_large_title_block: int = 0
    title_block_ratio: float = 0.0
    
    # Multi-column detection
    pages_with_multi_column: int = 0
    multi_column_ratio: float = 0.0


@dataclass
class PDFClassifierResult:
    """Result of PDF classification."""
    is_scanned: bool = False
    is_slide_like: bool = False
    signals: ClassifierSignals = field(default_factory=ClassifierSignals)
    confidence_notes: List[str] = field(default_factory=list)
    
    # Thresholds used (for transparency)
    scanned_threshold_chars_per_page: float = 50.0
    scanned_threshold_image_coverage: float = 0.5
    slide_like_threshold_aspect_ratio: float = 1.2  # landscape
    slide_like_threshold_words_per_page: float = 200.0
    slide_like_threshold_title_ratio: float = 0.5
    
    def to_dict(self) -> dict:
        """Convert to dictionary for QA report."""
        return {
            "is_scanned": self.is_scanned,
            "is_slide_like": self.is_slide_like,
            "signals": {
                "total_pages": self.signals.total_pages,
                "total_text_chars": self.signals.total_text_chars,
                "avg_chars_per_page": round(self.signals.avg_chars_per_page, 2),
                "text_coverage_ratio": round(self.signals.text_coverage_ratio, 2),
                "total_images": self.signals.total_images,
                "image_coverage_ratio": round(self.signals.image_coverage_ratio, 2),
                "avg_aspect_ratio": round(self.signals.avg_aspect_ratio, 2),
                "avg_words_per_page": round(self.signals.avg_words_per_page, 2),
                "avg_blocks_per_page": round(self.signals.avg_blocks_per_page, 2),
                "title_block_ratio": round(self.signals.title_block_ratio, 2),
                "multi_column_ratio": round(self.signals.multi_column_ratio, 2),
            },
            "confidence_notes": self.confidence_notes,
        }


class PDFClassifier:
    """
    Classifies PDF documents to determine optimal export strategy.
    
    Provides two orthogonal signals:
    A) is_scanned: Low text extraction + high image coverage
    B) is_slide_like: Landscape aspect ratio + low word density + title blocks
    """
    
    # Thresholds for scanned detection
    SCANNED_MIN_CHARS_PER_PAGE = 50  # Below this = likely scanned
    SCANNED_MIN_IMAGE_COVERAGE = 0.5  # Above this = likely scanned
    
    # Thresholds for slide-like detection
    SLIDE_LIKE_MIN_ASPECT_RATIO = 1.2  # Width/height > 1.2 = landscape
    SLIDE_LIKE_MAX_WORDS_PER_PAGE = 200  # Low word count suggests slides
    SLIDE_LIKE_MIN_TITLE_RATIO = 0.5  # >50% pages have title-like blocks
    
    # Multi-column detection
    MULTI_COLUMN_X_GAP_THRESHOLD = 50  # Minimum gap between columns in points
    
    def __init__(self):
        self._doc: Optional[fitz.Document] = None
    
    def classify(self, file_path: Union[str, Path]) -> PDFClassifierResult:
        """
        Classify a PDF document.
        
        Args:
            file_path: Path to the PDF file
            
        Returns:
            PDFClassifierResult with classification and signals
        """
        file_path = Path(file_path)
        if not file_path.exists():
            raise FileNotFoundError(f"PDF file not found: {file_path}")
        
        result = PDFClassifierResult()
        signals = ClassifierSignals()
        
        try:
            self._doc = fitz.open(str(file_path))
            
            # Gather signals
            self._analyze_pages(signals)
            self._analyze_images(signals)
            self._analyze_layout(signals)
            self._analyze_text_density(signals)
            self._detect_multi_column(signals)
            
            # Store signals in result
            result.signals = signals
            
            # Determine is_scanned
            result.is_scanned = self._determine_is_scanned(signals, result)
            
            # Determine is_slide_like
            result.is_slide_like = self._determine_is_slide_like(signals, result)
            
        finally:
            if self._doc:
                self._doc.close()
                self._doc = None
        
        return result
    
    def _analyze_pages(self, signals: ClassifierSignals):
        """Analyze basic page information."""
        if not self._doc:
            return
        
        signals.total_pages = len(self._doc)
        
        total_chars = 0
        pages_with_text = 0
        
        for page in self._doc:
            text = page.get_text()
            char_count = len(text.strip())
            total_chars += char_count
            
            if char_count > 10:  # Minimal text threshold
                pages_with_text += 1
        
        signals.total_text_chars = total_chars
        signals.pages_with_text = pages_with_text
        
        if signals.total_pages > 0:
            signals.avg_chars_per_page = total_chars / signals.total_pages
            signals.text_coverage_ratio = pages_with_text / signals.total_pages
    
    def _analyze_images(self, signals: ClassifierSignals):
        """Analyze image content in the PDF."""
        if not self._doc:
            return
        
        total_images = 0
        pages_with_large_images = 0
        
        for page in self._doc:
            page_rect = page.rect
            page_area = page_rect.width * page_rect.height
            
            image_list = page.get_images(full=True)
            total_images += len(image_list)
            
            # Check for large images (covering significant page area)
            large_image_found = False
            for img in image_list:
                try:
                    # Get image bbox if available
                    img_rects = page.get_image_rects(img[0])
                    for rect in img_rects:
                        img_area = rect.width * rect.height
                        if img_area > page_area * 0.5:  # >50% of page
                            large_image_found = True
                            break
                except Exception:
                    # If we can't get rect, assume it might be large
                    if len(image_list) == 1:
                        large_image_found = True
                
                if large_image_found:
                    break
            
            if large_image_found:
                pages_with_large_images += 1
        
        signals.total_images = total_images
        signals.pages_with_large_images = pages_with_large_images
        
        if signals.total_pages > 0:
            signals.avg_images_per_page = total_images / signals.total_pages
            signals.image_coverage_ratio = pages_with_large_images / signals.total_pages
    
    def _analyze_layout(self, signals: ClassifierSignals):
        """Analyze page layout characteristics."""
        if not self._doc:
            return
        
        total_width = 0
        total_height = 0
        landscape_count = 0
        pages_with_title = 0
        
        for page in self._doc:
            rect = page.rect
            total_width += rect.width
            total_height += rect.height
            
            if rect.width > rect.height:
                landscape_count += 1
            
            # Detect title-like blocks (large text at top of page)
            blocks = page.get_text("dict", flags=fitz.TEXT_PRESERVE_WHITESPACE)["blocks"]
            if self._has_title_block(blocks, rect):
                pages_with_title += 1
        
        if signals.total_pages > 0:
            signals.avg_page_width = total_width / signals.total_pages
            signals.avg_page_height = total_height / signals.total_pages
            
            if signals.avg_page_height > 0:
                signals.avg_aspect_ratio = signals.avg_page_width / signals.avg_page_height
            
            signals.is_landscape_dominant = landscape_count > signals.total_pages / 2
            signals.pages_with_large_title_block = pages_with_title
            signals.title_block_ratio = pages_with_title / signals.total_pages
    
    def _has_title_block(self, blocks: list, page_rect: fitz.Rect) -> bool:
        """Check if page has a title-like block at the top."""
        # Look for text blocks in top 20% of page with larger font
        top_threshold = page_rect.y0 + (page_rect.height * 0.2)
        
        for block in blocks:
            if block.get("type") != 0:  # Not a text block
                continue
            
            bbox = block.get("bbox", (0, 0, 0, 0))
            if bbox[1] > top_threshold:  # Not in top area
                continue
            
            # Check for larger font size in this block
            lines = block.get("lines", [])
            for line in lines:
                spans = line.get("spans", [])
                for span in spans:
                    font_size = span.get("size", 0)
                    if font_size >= 14:  # Larger than typical body text
                        return True
        
        return False
    
    def _analyze_text_density(self, signals: ClassifierSignals):
        """Analyze text density (words and blocks per page)."""
        if not self._doc:
            return
        
        total_words = 0
        total_blocks = 0
        
        for page in self._doc:
            text = page.get_text()
            words = text.split()
            total_words += len(words)
            
            blocks = page.get_text("blocks")
            total_blocks += len(blocks)
        
        if signals.total_pages > 0:
            signals.avg_words_per_page = total_words / signals.total_pages
            signals.avg_blocks_per_page = total_blocks / signals.total_pages
    
    def _detect_multi_column(self, signals: ClassifierSignals):
        """Detect multi-column layouts using x-coordinate clustering."""
        if not self._doc:
            return
        
        pages_with_multi_column = 0
        
        for page in self._doc:
            blocks = page.get_text("blocks")
            
            if len(blocks) < 4:  # Need enough blocks to detect columns
                continue
            
            # Get x-coordinates of block left edges
            x_coords = sorted(set(int(b[0]) for b in blocks if len(b) >= 4))
            
            if len(x_coords) < 2:
                continue
            
            # Look for significant gaps between x-coordinates
            gaps = []
            for i in range(1, len(x_coords)):
                gap = x_coords[i] - x_coords[i-1]
                if gap > self.MULTI_COLUMN_X_GAP_THRESHOLD:
                    gaps.append(gap)
            
            # If we have significant gaps, likely multi-column
            if len(gaps) >= 1:
                pages_with_multi_column += 1
        
        signals.pages_with_multi_column = pages_with_multi_column
        
        if signals.total_pages > 0:
            signals.multi_column_ratio = pages_with_multi_column / signals.total_pages
    
    def _determine_is_scanned(
        self, 
        signals: ClassifierSignals, 
        result: PDFClassifierResult
    ) -> bool:
        """
        Determine if PDF is scanned based on signals.
        
        Scanned PDFs have:
        - Very low text extraction (chars per page)
        - High image coverage (large images on most pages)
        """
        is_scanned = False
        
        # Low text extraction
        low_text = signals.avg_chars_per_page < self.SCANNED_MIN_CHARS_PER_PAGE
        
        # High image coverage
        high_images = signals.image_coverage_ratio >= self.SCANNED_MIN_IMAGE_COVERAGE
        
        if low_text and high_images:
            is_scanned = True
            result.confidence_notes.append(
                f"Detected as scanned: avg {signals.avg_chars_per_page:.0f} chars/page "
                f"(threshold: {self.SCANNED_MIN_CHARS_PER_PAGE}), "
                f"image coverage {signals.image_coverage_ratio:.1%} "
                f"(threshold: {self.SCANNED_MIN_IMAGE_COVERAGE:.0%})"
            )
        elif low_text:
            is_scanned = True
            result.confidence_notes.append(
                f"Detected as scanned: very low text extraction "
                f"({signals.avg_chars_per_page:.0f} chars/page)"
            )
        elif high_images and signals.text_coverage_ratio < 0.3:
            is_scanned = True
            result.confidence_notes.append(
                f"Detected as scanned: high image coverage with minimal text "
                f"(text on {signals.text_coverage_ratio:.0%} of pages)"
            )
        else:
            result.confidence_notes.append(
                f"Text-based PDF: {signals.avg_chars_per_page:.0f} chars/page, "
                f"text on {signals.text_coverage_ratio:.0%} of pages"
            )
        
        return is_scanned
    
    def _determine_is_slide_like(
        self, 
        signals: ClassifierSignals, 
        result: PDFClassifierResult
    ) -> bool:
        """
        Determine if PDF is slide-like based on signals.
        
        Slide-like PDFs have:
        - Landscape aspect ratio (width > height)
        - Low word density per page
        - Title-like blocks at top of pages
        """
        is_slide_like = False
        
        # Check aspect ratio (landscape)
        is_landscape = signals.avg_aspect_ratio >= self.SLIDE_LIKE_MIN_ASPECT_RATIO
        
        # Check word density
        low_word_density = signals.avg_words_per_page <= self.SLIDE_LIKE_MAX_WORDS_PER_PAGE
        
        # Check title blocks
        has_titles = signals.title_block_ratio >= self.SLIDE_LIKE_MIN_TITLE_RATIO
        
        # Slide-like if landscape AND (low density OR has titles)
        if is_landscape and (low_word_density or has_titles):
            is_slide_like = True
            reasons = ["landscape aspect ratio"]
            if low_word_density:
                reasons.append(f"low word density ({signals.avg_words_per_page:.0f} words/page)")
            if has_titles:
                reasons.append(f"title blocks on {signals.title_block_ratio:.0%} of pages")
            
            result.confidence_notes.append(
                f"Detected as slide-like: {', '.join(reasons)}"
            )
        elif is_landscape:
            result.confidence_notes.append(
                f"Landscape but document-like: {signals.avg_words_per_page:.0f} words/page"
            )
        else:
            result.confidence_notes.append(
                f"Document-like: portrait orientation, "
                f"{signals.avg_words_per_page:.0f} words/page"
            )
        
        return is_slide_like


def classify_pdf(file_path: Union[str, Path]) -> PDFClassifierResult:
    """
    Convenience function to classify a PDF file.
    
    Args:
        file_path: Path to the PDF file
        
    Returns:
        PDFClassifierResult with classification and signals
    """
    classifier = PDFClassifier()
    return classifier.classify(file_path)
