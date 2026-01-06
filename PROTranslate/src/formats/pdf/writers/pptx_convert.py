"""
TranslateProject - PPTX Convert Writer
=======================================
Implements the CONVERT_PPTX PDF export strategy:
- Each PDF page becomes one slide
- Consistent template style (minimal)
- Title detection and placement
- Bilingual: source then translation below
- Target-only: translation only

Uses python-pptx for PPTX generation.
"""

from dataclasses import dataclass, field
from typing import Optional, Callable
from pathlib import Path

from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.dml.color import RGBColor

from ..parser import PDFData, PageData, ContentBlock


@dataclass
class WriteResult:
    """Result of PPTX write operation."""
    success: bool
    output_path: str
    slides_written: int
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    
    # Statistics
    source_pages: int = 0
    blocks_processed: int = 0
    
    def to_dict(self) -> dict:
        """Convert to dictionary for QA report."""
        return {
            "success": self.success,
            "output_path": self.output_path,
            "slides_written": self.slides_written,
            "source_pages": self.source_pages,
            "blocks_processed": self.blocks_processed,
            "warnings": self.warnings,
            "errors": self.errors,
        }


class PPTXConvertWriter:
    """
    PPTX convert writer for PDF to PPTX conversion.
    
    Features:
    - 1 PDF page = 1 slide
    - Title detection and placement
    - Simple single-column layout
    - Bilingual output (source + translation)
    - Target-only output
    - Arabic RTL text support
    """
    
    # Slide dimensions (standard 16:9)
    SLIDE_WIDTH = Inches(13.333)
    SLIDE_HEIGHT = Inches(7.5)
    
    # Content areas
    TITLE_TOP = Inches(0.5)
    TITLE_HEIGHT = Inches(1.0)
    CONTENT_TOP = Inches(1.7)
    CONTENT_HEIGHT = Inches(5.5)
    MARGIN_LEFT = Inches(0.5)
    MARGIN_RIGHT = Inches(0.5)
    
    # Font sizes
    TITLE_FONT_SIZE = Pt(32)
    BODY_FONT_SIZE = Pt(18)
    SOURCE_FONT_SIZE = Pt(14)
    
    # Colors
    SOURCE_COLOR = RGBColor(128, 128, 128)  # Gray for source text
    
    # Font size threshold for title detection
    TITLE_MIN_FONT_SIZE = 16
    
    def __init__(self):
        self._prs: Optional[Presentation] = None
    
    def write_bilingual(
        self,
        pdf_data: PDFData,
        output_path: str | Path,
        translate_func: Callable[[str], str],
        source_lang: str = "en",
        target_lang: str = "ar"
    ) -> WriteResult:
        """
        Write bilingual PPTX (source then translation on each slide).
        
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
            slides_written=0,
            source_pages=pdf_data.page_count
        )
        
        try:
            self._prs = Presentation()
            self._prs.slide_width = self.SLIDE_WIDTH
            self._prs.slide_height = self.SLIDE_HEIGHT
            
            is_rtl_target = target_lang in ("ar", "he", "fa", "ur")
            is_rtl_source = source_lang in ("ar", "he", "fa", "ur")
            
            blocks_processed = 0
            
            for page_data in pdf_data.pages:
                # Check for multi-column warning
                if page_data.is_multi_column:
                    result.warnings.append(
                        f"Page {page_data.index + 1}: Multi-column layout detected. "
                        f"Using simplified single-column text placement."
                    )
                
                # Extract title and body
                title_text, body_blocks = self._extract_title_and_body(page_data)
                
                # Translate
                translated_title = translate_func(title_text) if title_text else ""
                translated_body = []
                for block in body_blocks:
                    original = block.text.strip()
                    if original:
                        translated = translate_func(original)
                        translated_body.append((original, translated))
                        blocks_processed += 1
                
                # Create slide
                self._add_bilingual_slide(
                    title_source=title_text,
                    title_translated=translated_title,
                    body_pairs=translated_body,
                    is_rtl_source=is_rtl_source,
                    is_rtl_target=is_rtl_target
                )
                
                if title_text:
                    blocks_processed += 1
            
            # Save presentation
            self._prs.save(str(output_path))
            
            result.success = True
            result.slides_written = len(self._prs.slides)
            result.blocks_processed = blocks_processed
            
        except Exception as e:
            result.errors.append(f"Failed to write PPTX: {str(e)}")
            
        finally:
            self._prs = None
        
        return result
    
    def write_target_only(
        self,
        pdf_data: PDFData,
        output_path: str | Path,
        translate_func: Callable[[str], str],
        target_lang: str = "ar"
    ) -> WriteResult:
        """
        Write target-only PPTX (only translated content).
        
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
            slides_written=0,
            source_pages=pdf_data.page_count
        )
        
        try:
            self._prs = Presentation()
            self._prs.slide_width = self.SLIDE_WIDTH
            self._prs.slide_height = self.SLIDE_HEIGHT
            
            is_rtl = target_lang in ("ar", "he", "fa", "ur")
            
            blocks_processed = 0
            
            for page_data in pdf_data.pages:
                # Check for multi-column warning
                if page_data.is_multi_column:
                    result.warnings.append(
                        f"Page {page_data.index + 1}: Multi-column layout detected. "
                        f"Using simplified single-column text placement."
                    )
                
                # Extract title and body
                title_text, body_blocks = self._extract_title_and_body(page_data)
                
                # Translate
                translated_title = translate_func(title_text) if title_text else ""
                translated_body = []
                for block in body_blocks:
                    original = block.text.strip()
                    if original:
                        translated = translate_func(original)
                        translated_body.append(translated)
                        blocks_processed += 1
                
                # Create slide
                self._add_target_only_slide(
                    title=translated_title,
                    body_texts=translated_body,
                    is_rtl=is_rtl
                )
                
                if title_text:
                    blocks_processed += 1
            
            # Save presentation
            self._prs.save(str(output_path))
            
            result.success = True
            result.slides_written = len(self._prs.slides)
            result.blocks_processed = blocks_processed
            
        except Exception as e:
            result.errors.append(f"Failed to write PPTX: {str(e)}")
            
        finally:
            self._prs = None
        
        return result
    
    def _extract_title_and_body(
        self, 
        page_data: PageData
    ) -> tuple[str, list[ContentBlock]]:
        """
        Extract title and body blocks from a page.
        
        Title detection:
        - First block with large font size
        - Located in top portion of page
        
        Returns:
            Tuple of (title_text, body_blocks)
        """
        text_blocks = page_data.text_blocks
        
        if not text_blocks:
            return "", []
        
        title_text = ""
        body_blocks = []
        title_found = False
        
        # Top 25% of page is title zone
        title_zone_bottom = page_data.height * 0.25
        
        for block in text_blocks:
            # Check if this could be a title
            if not title_found and block.y0 < title_zone_bottom:
                # Check font size
                max_font_size = 0
                for line in block.lines:
                    for span in line.spans:
                        if span.font_size and span.font_size > max_font_size:
                            max_font_size = span.font_size
                
                if max_font_size >= self.TITLE_MIN_FONT_SIZE:
                    title_text = block.text.strip()
                    title_found = True
                    continue
            
            body_blocks.append(block)
        
        return title_text, body_blocks
    
    def _add_bilingual_slide(
        self,
        title_source: str,
        title_translated: str,
        body_pairs: list[tuple[str, str]],
        is_rtl_source: bool,
        is_rtl_target: bool
    ):
        """Add a bilingual slide with source and translation."""
        if self._prs is None:
            return
        
        # Use blank layout
        blank_layout = self._prs.slide_layouts[6]  # Blank
        slide = self._prs.slides.add_slide(blank_layout)
        
        content_width = self.SLIDE_WIDTH - self.MARGIN_LEFT - self.MARGIN_RIGHT
        
        # Add title (translated, with source below)
        if title_translated or title_source:
            title_box = slide.shapes.add_textbox(
                self.MARGIN_LEFT,
                self.TITLE_TOP,
                content_width,
                self.TITLE_HEIGHT
            )
            tf = title_box.text_frame
            tf.word_wrap = True
            
            # Translated title
            if title_translated:
                p = tf.paragraphs[0]
                p.text = title_translated
                p.font.size = self.TITLE_FONT_SIZE
                p.font.bold = True
                p.alignment = PP_ALIGN.RIGHT if is_rtl_target else PP_ALIGN.LEFT
            
            # Source title (smaller, gray)
            if title_source:
                p = tf.add_paragraph()
                p.text = title_source
                p.font.size = self.SOURCE_FONT_SIZE
                p.font.color.rgb = self.SOURCE_COLOR
                p.font.italic = True
                p.alignment = PP_ALIGN.RIGHT if is_rtl_source else PP_ALIGN.LEFT
        
        # Add body content
        if body_pairs:
            body_box = slide.shapes.add_textbox(
                self.MARGIN_LEFT,
                self.CONTENT_TOP,
                content_width,
                self.CONTENT_HEIGHT
            )
            tf = body_box.text_frame
            tf.word_wrap = True
            
            first_para = True
            for source, translated in body_pairs:
                # Translated text
                if first_para:
                    p = tf.paragraphs[0]
                    first_para = False
                else:
                    p = tf.add_paragraph()
                
                p.text = translated
                p.font.size = self.BODY_FONT_SIZE
                p.alignment = PP_ALIGN.RIGHT if is_rtl_target else PP_ALIGN.LEFT
                
                # Source text (smaller, gray)
                p = tf.add_paragraph()
                p.text = source
                p.font.size = self.SOURCE_FONT_SIZE
                p.font.color.rgb = self.SOURCE_COLOR
                p.font.italic = True
                p.alignment = PP_ALIGN.RIGHT if is_rtl_source else PP_ALIGN.LEFT
                
                # Spacing
                p = tf.add_paragraph()
                p.text = ""
    
    def _add_target_only_slide(
        self,
        title: str,
        body_texts: list[str],
        is_rtl: bool
    ):
        """Add a target-only slide with just translated content."""
        if self._prs is None:
            return
        
        # Use blank layout
        blank_layout = self._prs.slide_layouts[6]  # Blank
        slide = self._prs.slides.add_slide(blank_layout)
        
        content_width = self.SLIDE_WIDTH - self.MARGIN_LEFT - self.MARGIN_RIGHT
        
        # Add title
        if title:
            title_box = slide.shapes.add_textbox(
                self.MARGIN_LEFT,
                self.TITLE_TOP,
                content_width,
                self.TITLE_HEIGHT
            )
            tf = title_box.text_frame
            tf.word_wrap = True
            
            p = tf.paragraphs[0]
            p.text = title
            p.font.size = self.TITLE_FONT_SIZE
            p.font.bold = True
            p.alignment = PP_ALIGN.RIGHT if is_rtl else PP_ALIGN.LEFT
        
        # Add body content
        if body_texts:
            body_box = slide.shapes.add_textbox(
                self.MARGIN_LEFT,
                self.CONTENT_TOP,
                content_width,
                self.CONTENT_HEIGHT
            )
            tf = body_box.text_frame
            tf.word_wrap = True
            
            first_para = True
            for text in body_texts:
                if first_para:
                    p = tf.paragraphs[0]
                    first_para = False
                else:
                    p = tf.add_paragraph()
                
                p.text = text
                p.font.size = self.BODY_FONT_SIZE
                p.alignment = PP_ALIGN.RIGHT if is_rtl else PP_ALIGN.LEFT


def write_pptx_convert(
    pdf_data: PDFData,
    output_path: str | Path,
    translate_func: Callable[[str], str],
    mode: str = "bilingual",
    source_lang: str = "en",
    target_lang: str = "ar"
) -> WriteResult:
    """
    Convenience function to write PPTX convert output.
    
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
    writer = PPTXConvertWriter()
    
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
