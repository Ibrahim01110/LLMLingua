"""
TranslateProject - PDF Parser
==============================
Extracts structured text blocks from PDF documents using PyMuPDF.
Provides per-page blocks with bounding boxes and best-effort reading order.
"""

from dataclasses import dataclass, field
from typing import Optional, Iterator, Union, List, Tuple
from pathlib import Path
from enum import Enum

import fitz  # PyMuPDF

from .tables import Table, TableExtractor


class BlockType(Enum):
    """Type of content block."""
    TEXT = "text"
    IMAGE = "image"
    DRAWING = "drawing"


@dataclass
class TextSpan:
    """A span of text with consistent formatting."""
    text: str
    font_name: Optional[str] = None
    font_size: Optional[float] = None
    is_bold: bool = False
    is_italic: bool = False
    color: Optional[int] = None  # RGB as integer


@dataclass
class TextLine:
    """A line of text containing multiple spans."""
    spans: List[TextSpan] = field(default_factory=list)
    bbox: Tuple[float, float, float, float] = (0, 0, 0, 0)  # x0, y0, x1, y1
    
    @property
    def text(self) -> str:
        """Get full text of the line."""
        return "".join(span.text for span in self.spans)


@dataclass
class ContentBlock:
    """A block of content extracted from a PDF page."""
    block_type: BlockType
    page_index: int
    block_index: int
    bbox: Tuple[float, float, float, float]  # x0, y0, x1, y1

    # Text content (for TEXT blocks)
    lines: List[TextLine] = field(default_factory=list)
    
    # Image info (for IMAGE blocks)
    image_index: Optional[int] = None
    
    @property
    def text(self) -> str:
        """Get full text of the block."""
        return "\n".join(line.text for line in self.lines)
    
    @property
    def x0(self) -> float:
        return self.bbox[0]
    
    @property
    def y0(self) -> float:
        return self.bbox[1]
    
    @property
    def x1(self) -> float:
        return self.bbox[2]
    
    @property
    def y1(self) -> float:
        return self.bbox[3]
    
    @property
    def width(self) -> float:
        return self.x1 - self.x0
    
    @property
    def height(self) -> float:
        return self.y1 - self.y0
    
    @property
    def center_x(self) -> float:
        return (self.x0 + self.x1) / 2
    
    @property
    def center_y(self) -> float:
        return (self.y0 + self.y1) / 2


@dataclass
class PageData:
    """Extracted data from a single PDF page."""
    index: int
    width: float
    height: float
    blocks: List[ContentBlock] = field(default_factory=list)

    # Tables
    tables: List[Table] = field(default_factory=list)

    # Layout analysis
    is_multi_column: bool = False
    column_count: int = 1

    # Warnings
    warnings: List[str] = field(default_factory=list)

    @property
    def text_blocks(self) -> List[ContentBlock]:
        """Get only text blocks."""
        return [b for b in self.blocks if b.block_type == BlockType.TEXT]

    @property
    def image_blocks(self) -> List[ContentBlock]:
        """Get only image blocks."""
        return [b for b in self.blocks if b.block_type == BlockType.IMAGE]
    
    @property
    def full_text(self) -> str:
        """Get all text from the page."""
        return "\n\n".join(b.text for b in self.text_blocks if b.text.strip())
    
    @property
    def word_count(self) -> int:
        """Count words on the page."""
        return len(self.full_text.split())
    
    @property
    def char_count(self) -> int:
        """Count characters on the page."""
        return len(self.full_text)


@dataclass
class PDFData:
    """Extracted data from entire PDF document."""
    source_path: str
    pages: List[PageData] = field(default_factory=list)

    # Document-level stats
    total_text_chars: int = 0
    total_images: int = 0

    # Warnings
    warnings: List[str] = field(default_factory=list)
    
    @property
    def page_count(self) -> int:
        return len(self.pages)
    
    @property
    def total_blocks(self) -> int:
        return sum(len(page.blocks) for page in self.pages)
    
    @property
    def total_text_blocks(self) -> int:
        return sum(len(page.text_blocks) for page in self.pages)
    
    def iter_text_blocks(self) -> Iterator[ContentBlock]:
        """Iterate over all text blocks in reading order."""
        for page in self.pages:
            for block in page.text_blocks:
                yield block
    
    def get_extraction_stats(self) -> dict:
        """Get extraction statistics for QA report."""
        return {
            "pages": self.page_count,
            "blocks": self.total_blocks,
            "text_blocks": self.total_text_blocks,
            "text_chars": self.total_text_chars,
            "images_detected": self.total_images,
        }


class PDFParser:
    """
    Parser for extracting structured text from PDF documents.
    
    Features:
    - Per-page block extraction with bounding boxes
    - Best-effort reading order
    - Multi-column layout detection
    - Font and formatting information
    """
    
    # Multi-column detection threshold
    COLUMN_GAP_THRESHOLD = 30  # Minimum gap between columns in points
    
    def __init__(self):
        self._doc: Optional[fitz.Document] = None
    
    def parse(self, file_path: Union[str, Path]) -> PDFData:
        """
        Parse a PDF file and extract all text blocks.
        
        Args:
            file_path: Path to the PDF file
            
        Returns:
            PDFData containing all extracted information
        """
        file_path = Path(file_path)
        if not file_path.exists():
            raise FileNotFoundError(f"PDF file not found: {file_path}")
        
        data = PDFData(source_path=str(file_path))
        
        try:
            self._doc = fitz.open(str(file_path))
            
            total_chars = 0
            total_images = 0
            
            for page_idx, page in enumerate(self._doc):
                page_data = self._parse_page(page, page_idx)
                data.pages.append(page_data)
                
                total_chars += page_data.char_count
                total_images += len(page_data.image_blocks)
                
                # Propagate page warnings
                data.warnings.extend(page_data.warnings)
            
            data.total_text_chars = total_chars
            data.total_images = total_images
            
        finally:
            if self._doc:
                self._doc.close()
                self._doc = None
        
        return data
    
    def _parse_page(self, page: fitz.Page, page_index: int) -> PageData:
        """Parse a single page and extract blocks."""
        rect = page.rect
        
        page_data = PageData(
            index=page_index,
            width=rect.width,
            height=rect.height
        )
        
        # Extract text blocks with detailed information
        text_dict = page.get_text("dict", flags=fitz.TEXT_PRESERVE_WHITESPACE)
        
        block_index = 0
        for block in text_dict.get("blocks", []):
            content_block = self._extract_block(block, page_index, block_index)
            if content_block:
                page_data.blocks.append(content_block)
                block_index += 1
        
        # Extract image blocks
        for img_index, img in enumerate(page.get_images(full=True)):
            try:
                img_rects = page.get_image_rects(img[0])
                for rect in img_rects:
                    img_block = ContentBlock(
                        block_type=BlockType.IMAGE,
                        page_index=page_index,
                        block_index=block_index,
                        bbox=(rect.x0, rect.y0, rect.x1, rect.y1),
                        image_index=img_index
                    )
                    page_data.blocks.append(img_block)
                    block_index += 1
            except Exception:
                # Skip images we can't get rects for
                pass

        # Extract tables
        table_extractor = TableExtractor()
        page_data.tables = table_extractor.extract_from_page(page, page_index)
        page_data.warnings.extend(table_extractor.warnings)

        # Sort blocks in reading order
        self._sort_blocks_reading_order(page_data)

        # Detect multi-column layout
        self._detect_columns(page_data)
        
        return page_data
    
    def _extract_block(
        self, 
        block: dict, 
        page_index: int, 
        block_index: int
    ) -> Optional[ContentBlock]:
        """Extract a content block from PyMuPDF block dict."""
        block_type = block.get("type", 0)
        
        if block_type != 0:  # Not a text block
            return None
        
        bbox = block.get("bbox", (0, 0, 0, 0))
        
        content_block = ContentBlock(
            block_type=BlockType.TEXT,
            page_index=page_index,
            block_index=block_index,
            bbox=bbox
        )
        
        # Extract lines and spans
        for line_dict in block.get("lines", []):
            line = self._extract_line(line_dict)
            if line and line.text.strip():
                content_block.lines.append(line)
        
        # Only return if we have actual text
        if content_block.text.strip():
            return content_block
        
        return None
    
    def _extract_line(self, line_dict: dict) -> Optional[TextLine]:
        """Extract a text line from PyMuPDF line dict."""
        bbox = line_dict.get("bbox", (0, 0, 0, 0))
        
        line = TextLine(bbox=bbox)
        
        for span_dict in line_dict.get("spans", []):
            span = self._extract_span(span_dict)
            if span:
                line.spans.append(span)
        
        return line if line.spans else None
    
    def _extract_span(self, span_dict: dict) -> Optional[TextSpan]:
        """Extract a text span from PyMuPDF span dict."""
        text = span_dict.get("text", "")
        
        if not text:
            return None
        
        font_name = span_dict.get("font", "")
        font_size = span_dict.get("size", 0)
        flags = span_dict.get("flags", 0)
        color = span_dict.get("color", 0)
        
        # Decode font flags
        is_bold = bool(flags & 2**4)  # Bit 4 = bold
        is_italic = bool(flags & 2**1)  # Bit 1 = italic
        
        return TextSpan(
            text=text,
            font_name=font_name if font_name else None,
            font_size=font_size if font_size > 0 else None,
            is_bold=is_bold,
            is_italic=is_italic,
            color=color
        )
    
    def _sort_blocks_reading_order(self, page_data: PageData):
        """
        Sort blocks in reading order (top-to-bottom, left-to-right).
        
        For multi-column layouts, this attempts to read column by column.
        """
        if not page_data.blocks:
            return
        
        # Simple sort: primarily by y (top to bottom), then by x (left to right)
        # This works well for single-column documents
        page_data.blocks.sort(key=lambda b: (b.y0, b.x0))
    
    def _detect_columns(self, page_data: PageData):
        """
        Detect multi-column layout using x-coordinate clustering.
        
        Logs a warning if multi-column is detected.
        """
        text_blocks = page_data.text_blocks
        
        if len(text_blocks) < 3:
            return
        
        # Get x-coordinates of block left edges
        x_coords = sorted(set(int(b.x0) for b in text_blocks))
        
        if len(x_coords) < 2:
            return
        
        # Find significant gaps
        gaps = []
        for i in range(1, len(x_coords)):
            gap = x_coords[i] - x_coords[i-1]
            if gap > self.COLUMN_GAP_THRESHOLD:
                gaps.append((x_coords[i-1], x_coords[i], gap))
        
        if gaps:
            page_data.is_multi_column = True
            page_data.column_count = len(gaps) + 1
            page_data.warnings.append(
                f"Page {page_data.index + 1}: Multi-column layout detected "
                f"({page_data.column_count} columns). "
                f"Reading order may not be optimal."
            )


def parse_pdf(file_path: Union[str, Path]) -> PDFData:
    """
    Convenience function to parse a PDF file.
    
    Args:
        file_path: Path to the PDF file
        
    Returns:
        PDFData containing all extracted information
    """
    parser = PDFParser()
    return parser.parse(file_path)


# Backward compatibility aliases for tests
LineData = TextLine
SpanData = TextSpan
