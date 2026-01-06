"""
TranslateProject - DOCX Rebuild Writer
=======================================
Implements the CONVERT_DOCX PDF export strategy:
- Rebuilds PDF content into a clean DOCX document
- Semantic structure: headings, paragraphs, lists (best-effort)
- Bilingual: source then translation below
- Target-only: translation only

Uses python-docx for DOCX generation.
"""

from dataclasses import dataclass, field
from typing import Optional, Callable, Union, List, Tuple
from pathlib import Path

try:
    from docx import Document
    from docx.shared import Pt, Inches, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.enum.style import WD_STYLE_TYPE
    DOCX_AVAILABLE = True
except ImportError:
    DOCX_AVAILABLE = False

from ..parser import PDFData, PageData, ContentBlock


@dataclass
class WriteResult:
    """Result of DOCX write operation."""
    success: bool
    output_path: str
    pages_written: int
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    
    # Statistics
    source_pages: int = 0
    paragraphs_written: int = 0
    blocks_processed: int = 0
    
    def to_dict(self) -> dict:
        """Convert to dictionary for QA report."""
        return {
            "success": self.success,
            "output_path": self.output_path,
            "pages_written": self.pages_written,
            "source_pages": self.source_pages,
            "paragraphs_written": self.paragraphs_written,
            "blocks_processed": self.blocks_processed,
            "warnings": self.warnings,
            "errors": self.errors,
        }


class DOCXRebuildWriter:
    """
    DOCX rebuild writer for PDF to DOCX conversion.
    
    Features:
    - Semantic structure detection (headings, paragraphs)
    - Bilingual output (source + translation)
    - Target-only output
    - Arabic RTL paragraph support
    """
    
    # Font size thresholds for heading detection
    HEADING1_MIN_SIZE = 18
    HEADING2_MIN_SIZE = 14
    
    # Default styling
    DEFAULT_FONT_SIZE = 11
    SOURCE_COLOR = RGBColor(100, 100, 100) if DOCX_AVAILABLE else None  # Gray for source
    
    def __init__(self):
        if not DOCX_AVAILABLE:
            raise ImportError(
                "python-docx is required for DOCX export. "
                "Install with: pip install python-docx"
            )
        self._doc: Optional[Document] = None
    
    def write_bilingual(
        self,
        pdf_data: PDFData,
        output_path: str | Path,
        translate_func: Callable[[str], str],
        source_lang: str = "en",
        target_lang: str = "ar"
    ) -> WriteResult:
        """
        Write bilingual DOCX (source then translation below).
        
        Args:
            pdf_data: Parsed PDF data
            output_path: Output file path
            translate_func: Function to translate text
            source_lang: Source language code
            target_lang: Target language code
            
        Returns:
            WriteResult with operation details
        """
        output_path = Path(output_path)
        result = WriteResult(
            success=False,
            output_path=str(output_path),
            pages_written=0,
            source_pages=pdf_data.page_count
        )
        
        try:
            self._doc = Document()
            self._setup_styles()
            
            is_rtl_target = target_lang in ("ar", "he", "fa", "ur")
            is_rtl_source = source_lang in ("ar", "he", "fa", "ur")
            
            paragraphs_written = 0
            blocks_processed = 0
            
            for page_idx, page_data in enumerate(pdf_data.pages):
                # Add page separator (except for first page)
                if page_idx > 0:
                    self._doc.add_page_break()
                
                # Process each text block
                for block in page_data.text_blocks:
                    original_text = block.text.strip()
                    if not original_text:
                        continue
                    
                    # Translate
                    translated_text = translate_func(original_text)
                    
                    # Detect block type (heading vs paragraph)
                    is_heading, heading_level = self._detect_heading(block)
                    
                    # Add source text (gray, smaller)
                    self._add_source_paragraph(
                        original_text, 
                        is_heading, 
                        heading_level,
                        is_rtl_source
                    )
                    paragraphs_written += 1
                    
                    # Add translated text
                    self._add_translated_paragraph(
                        translated_text,
                        is_heading,
                        heading_level,
                        is_rtl_target
                    )
                    paragraphs_written += 1
                    
                    # Add spacing between blocks
                    self._doc.add_paragraph()
                    
                    blocks_processed += 1
            
            # Save document
            self._doc.save(str(output_path))
            
            result.success = True
            result.pages_written = pdf_data.page_count
            result.paragraphs_written = paragraphs_written
            result.blocks_processed = blocks_processed
            
        except Exception as e:
            result.errors.append(f"Failed to write DOCX: {str(e)}")
            
        finally:
            self._doc = None
        
        return result
    
    def write_target_only(
        self,
        pdf_data: PDFData,
        output_path: str | Path,
        translate_func: Callable[[str], str],
        target_lang: str = "ar"
    ) -> WriteResult:
        """
        Write target-only DOCX (only translated content).
        
        Args:
            pdf_data: Parsed PDF data
            output_path: Output file path
            translate_func: Function to translate text
            target_lang: Target language code
            
        Returns:
            WriteResult with operation details
        """
        output_path = Path(output_path)
        result = WriteResult(
            success=False,
            output_path=str(output_path),
            pages_written=0,
            source_pages=pdf_data.page_count
        )
        
        try:
            self._doc = Document()
            self._setup_styles()
            
            is_rtl = target_lang in ("ar", "he", "fa", "ur")
            
            paragraphs_written = 0
            blocks_processed = 0
            
            for page_idx, page_data in enumerate(pdf_data.pages):
                # Add page separator (except for first page)
                if page_idx > 0:
                    self._doc.add_page_break()
                
                # Process each text block
                for block in page_data.text_blocks:
                    original_text = block.text.strip()
                    if not original_text:
                        continue
                    
                    # Translate
                    translated_text = translate_func(original_text)
                    
                    # Detect block type
                    is_heading, heading_level = self._detect_heading(block)
                    
                    # Add translated text only
                    self._add_translated_paragraph(
                        translated_text,
                        is_heading,
                        heading_level,
                        is_rtl
                    )
                    paragraphs_written += 1
                    
                    blocks_processed += 1
            
            # Save document
            self._doc.save(str(output_path))
            
            result.success = True
            result.pages_written = pdf_data.page_count
            result.paragraphs_written = paragraphs_written
            result.blocks_processed = blocks_processed
            
        except Exception as e:
            result.errors.append(f"Failed to write DOCX: {str(e)}")
            
        finally:
            self._doc = None
        
        return result
    
    def _setup_styles(self):
        """Set up document styles."""
        if self._doc is None:
            return
        
        # Styles are already defined in python-docx
        # We'll use built-in styles: Heading 1, Heading 2, Normal
        pass
    
    def _detect_heading(self, block: ContentBlock) -> tuple[bool, int]:
        """
        Detect if a block is a heading based on font size.
        
        Returns:
            Tuple of (is_heading, heading_level)
        """
        max_font_size = 0
        
        for line in block.lines:
            for span in line.spans:
                if span.font_size and span.font_size > max_font_size:
                    max_font_size = span.font_size
        
        if max_font_size >= self.HEADING1_MIN_SIZE:
            return True, 1
        elif max_font_size >= self.HEADING2_MIN_SIZE:
            return True, 2
        
        return False, 0
    
    def _add_source_paragraph(
        self,
        text: str,
        is_heading: bool,
        heading_level: int,
        is_rtl: bool
    ):
        """Add source text paragraph (styled as secondary)."""
        if self._doc is None:
            return
        
        if is_heading:
            # Add as heading but with source styling
            para = self._doc.add_heading(text, level=heading_level)
        else:
            para = self._doc.add_paragraph(text)
        
        # Style as source (gray, slightly smaller)
        for run in para.runs:
            run.font.color.rgb = self.SOURCE_COLOR
            run.font.size = Pt(self.DEFAULT_FONT_SIZE - 1)
            run.font.italic = True
        
        # Set alignment for RTL
        if is_rtl:
            para.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    
    def _add_translated_paragraph(
        self,
        text: str,
        is_heading: bool,
        heading_level: int,
        is_rtl: bool
    ):
        """Add translated text paragraph."""
        if self._doc is None:
            return
        
        if is_heading:
            para = self._doc.add_heading(text, level=heading_level)
        else:
            para = self._doc.add_paragraph(text)
        
        # Set font size
        for run in para.runs:
            run.font.size = Pt(self.DEFAULT_FONT_SIZE)
        
        # Set alignment for RTL
        if is_rtl:
            para.alignment = WD_ALIGN_PARAGRAPH.RIGHT


def write_docx_rebuild(
    pdf_data: PDFData,
    output_path: str | Path,
    translate_func: Callable[[str], str],
    mode: str = "bilingual",
    source_lang: str = "en",
    target_lang: str = "ar"
) -> WriteResult:
    """
    Convenience function to write DOCX rebuild output.
    
    Args:
        pdf_data: Parsed PDF data
        output_path: Output file path
        translate_func: Function to translate text
        mode: "bilingual" or "target-only"
        source_lang: Source language code
        target_lang: Target language code
        
    Returns:
        WriteResult with operation details
    """
    writer = DOCXRebuildWriter()
    
    if mode == "bilingual":
        return writer.write_bilingual(
            pdf_data,
            output_path,
            translate_func,
            source_lang,
            target_lang
        )
    else:
        return writer.write_target_only(
            pdf_data,
            output_path,
            translate_func,
            target_lang
        )
