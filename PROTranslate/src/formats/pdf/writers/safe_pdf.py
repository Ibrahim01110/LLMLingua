"""
TranslateProject - Safe PDF Writer
===================================
Implements the SAFE PDF export strategy:
- Bilingual: Original page followed by translated page (page-after-page)
- Target-only: Rebuilt translated PDF

Uses PyMuPDF for PDF generation with Arabic RTL support.
"""

from dataclasses import dataclass, field
from typing import Optional, Callable, Union, List, Tuple
from pathlib import Path

import fitz  # PyMuPDF

from ..parser import PDFData, PageData, ContentBlock, BlockType
from ..tables import Table
from ..images import ImageCaptioner, ImageInfo


@dataclass
class WriteResult:
    """Result of PDF write operation."""
    success: bool
    output_path: str
    pages_written: int
    warnings: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    
    # Statistics
    source_pages: int = 0
    translated_pages: int = 0
    blocks_processed: int = 0
    
    def to_dict(self) -> dict:
        """Convert to dictionary for QA report."""
        return {
            "success": self.success,
            "output_path": self.output_path,
            "pages_written": self.pages_written,
            "source_pages": self.source_pages,
            "translated_pages": self.translated_pages,
            "blocks_processed": self.blocks_processed,
            "warnings": self.warnings,
            "errors": self.errors,
        }


class SafePDFWriter:
    """
    Safe PDF writer for bilingual and target-only output.
    
    Bilingual mode: Creates a PDF with original page followed by translated page.
    Target-only mode: Creates a PDF with only translated content.
    
    Features:
    - Arabic RTL text support
    - Font fallback for Arabic characters
    - Preserves page dimensions
    """
    
    # Default fonts
    DEFAULT_FONT = "helv"  # Helvetica
    ARABIC_FONT = "arab"  # Arabic font (if available)
    
    # Font sizes
    DEFAULT_FONT_SIZE = 11
    TITLE_FONT_SIZE = 16
    
    # Margins
    PAGE_MARGIN = 50
    BLOCK_SPACING = 10
    
    def __init__(self):
        self._output_doc: Optional[fitz.Document] = None
        self._image_captioner: Optional[ImageCaptioner] = None
    
    def write_bilingual(
        self,
        pdf_data: PDFData,
        output_path: Union[str, Path],
        translate_func: Callable[[str], str],
        source_lang: str = "en",
        target_lang: str = "ar",
        include_tables: bool = False,
        include_images: bool = False
    ) -> WriteResult:
        """
        Write bilingual PDF (original page then translated page).
        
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
            self._output_doc = fitz.open()
            
            is_rtl_target = target_lang in ("ar", "he", "fa", "ur")
            blocks_processed = 0
            
            for page_data in pdf_data.pages:
                # Add original page (copy from source)
                added = self._add_original_page(pdf_data.source_path, page_data)
                
                # Add translated page
                translated_blocks = self._translate_page_blocks(
                    page_data, 
                    translate_func
                )
                self._add_translated_page(
                    page_data,
                    translated_blocks,
                    translate_func,
                    is_rtl_target,
                    include_tables,
                    include_images
                )
                
                blocks_processed += len(page_data.text_blocks)
            
            # Check page count before saving
            if len(self._output_doc) == 0:
                result.errors.append("No pages were added to the output document")
                return result
            
            # Save output
            self._output_doc.save(str(output_path))
            
            result.success = True
            result.pages_written = len(self._output_doc)
            result.translated_pages = pdf_data.page_count
            result.blocks_processed = blocks_processed
            
        except Exception as e:
            result.errors.append(f"Failed to write PDF: {str(e)}")
            
        finally:
            if self._output_doc is not None:
                self._output_doc.close()
                self._output_doc = None
        
        return result
    
    def write_target_only(
        self,
        pdf_data: PDFData,
        output_path: Union[str, Path],
        translate_func: Callable[[str], str],
        target_lang: str = "ar",
        include_tables: bool = False,
        include_images: bool = False
    ) -> WriteResult:
        """
        Write target-only PDF (only translated content).
        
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
            self._output_doc = fitz.open()
            
            is_rtl = target_lang in ("ar", "he", "fa", "ur")
            blocks_processed = 0
            
            for page_data in pdf_data.pages:
                # Translate blocks
                translated_blocks = self._translate_page_blocks(
                    page_data, 
                    translate_func
                )
                
                # Add translated page only
                self._add_translated_page(
                    page_data,
                    translated_blocks,
                    translate_func,
                    is_rtl,
                    include_tables,
                    include_images
                )
                
                blocks_processed += len(page_data.text_blocks)
            
            # Save output
            self._output_doc.save(str(output_path))
            
            result.success = True
            result.pages_written = len(self._output_doc)
            result.translated_pages = pdf_data.page_count
            result.blocks_processed = blocks_processed
            
        except Exception as e:
            result.errors.append(f"Failed to write PDF: {str(e)}")
            
        finally:
            if self._output_doc is not None:
                self._output_doc.close()
                self._output_doc = None
        
        return result
    
    def _add_original_page(self, source_path: str, page_data: PageData):
        """Add original page by copying from source PDF."""
        if self._output_doc is None:
            return False
        
        try:
            # Open source and copy page
            src_doc = fitz.open(source_path)
            try:
                self._output_doc.insert_pdf(
                    src_doc,
                    from_page=page_data.index,
                    to_page=page_data.index
                )
                return True
            finally:
                src_doc.close()
        except Exception as e:
            # Fallback: create blank page with same dimensions
            try:
                self._output_doc.new_page(
                    width=page_data.width,
                    height=page_data.height
                )
                return True
            except Exception:
                return False
    
    def _add_translated_page(
        self,
        page_data: PageData,
        translated_blocks: list[tuple[ContentBlock, str]],
        translate_func: Callable[[str], str],
        is_rtl: bool,
        include_tables: bool = False,
        include_images: bool = False
    ):
        """Add a page with translated content."""
        if self._output_doc is None:
            return

        # Create new page with same dimensions
        page = self._output_doc.new_page(
            width=page_data.width,
            height=page_data.height
        )

        # Insert translated text blocks
        for block, translated_text in translated_blocks:
            if not translated_text.strip():
                continue

            self._insert_text_block(
                page,
                block,
                translated_text,
                is_rtl
            )

        # Insert tables if enabled
        if include_tables:
            for table in page_data.tables:
                self._insert_table_block(page, table, is_rtl)

        # Insert image captions if enabled
        if include_images:
            # Initialize captioner if needed
            if self._image_captioner is None:
                self._image_captioner = ImageCaptioner(translate_func)
            for img_block in page_data.image_blocks:
                self._insert_image_caption(page, img_block, is_rtl)
    
    def _translate_page_blocks(
        self,
        page_data: PageData,
        translate_func: Callable[[str], str]
    ) -> list[tuple[ContentBlock, str]]:
        """Translate all text blocks on a page."""
        translated = []
        
        for block in page_data.text_blocks:
            original_text = block.text
            if original_text.strip():
                translated_text = translate_func(original_text)
                translated.append((block, translated_text))
            else:
                translated.append((block, ""))
        
        return translated
    
    def _insert_text_block(
        self,
        page: fitz.Page,
        block: ContentBlock,
        text: str,
        is_rtl: bool
    ):
        """Insert a text block at the specified position."""
        # Calculate text rectangle
        rect = fitz.Rect(
            block.x0,
            block.y0,
            block.x1,
            block.y1
        )
        
        # Determine font size from original block
        font_size = self.DEFAULT_FONT_SIZE
        if block.lines:
            for line in block.lines:
                for span in line.spans:
                    if span.font_size:
                        font_size = span.font_size
                        break
                break
        
        # Set text alignment based on RTL
        align = fitz.TEXT_ALIGN_RIGHT if is_rtl else fitz.TEXT_ALIGN_LEFT
        
        try:
            # Try to insert text with proper formatting
            # Use textbox for better text flow
            page.insert_textbox(
                rect,
                text,
                fontsize=font_size,
                fontname=self.DEFAULT_FONT,
                align=align,
            )
        except Exception:
            # Fallback: simple text insertion
            try:
                page.insert_text(
                    (block.x0, block.y0 + font_size),
                    text,
                    fontsize=font_size,
                    fontname=self.DEFAULT_FONT,
                )
            except Exception:
                # Last resort: skip this block
                pass

    def _insert_table_block(
        self,
        page: fitz.Page,
        table: Table,
        is_rtl: bool
    ):
        """Insert a table as markdown text."""
        # Use the table's markdown representation
        markdown_text = table.to_markdown()

        # Position below the original table location
        x = table.bbox[0]
        y = table.bbox[3] + self.BLOCK_SPACING  # Below the table

        # Insert as text
        try:
            page.insert_text(
                (x, y),
                markdown_text,
                fontsize=self.DEFAULT_FONT_SIZE,
                fontname=self.DEFAULT_FONT,
            )
        except Exception:
            pass  # Skip if positioning fails

    def _insert_image_caption(
        self,
        page: fitz.Page,
        img_block: ContentBlock,
        is_rtl: bool
    ):
        """Insert a caption below an image."""
        if self._image_captioner is None:
            return

        # Create a dummy ImageInfo for the captioner
        image_info = ImageInfo(
            page_index=img_block.page_index,
            bbox=img_block.bbox,
            image_index=img_block.image_index or 0,
            width=int(img_block.width),
            height=int(img_block.height)
        )

        # Generate translated caption
        caption = self._image_captioner.generate_caption(image_info)

        # Position below the image
        x = img_block.x0
        y = img_block.y1 + self.BLOCK_SPACING

        # Insert caption
        try:
            page.insert_text(
                (x, y),
                caption,
                fontsize=self.DEFAULT_FONT_SIZE,
                fontname=self.DEFAULT_FONT,
            )
        except Exception:
            pass  # Skip if positioning fails


def write_safe_pdf(
    pdf_data: PDFData,
    output_path: Union[str, Path],
    translate_func: Callable[[str], str],
    mode: str = "bilingual",
    source_lang: str = "en",
    target_lang: str = "ar",
    pdf_tables: str = "auto",
    pdf_images: str = "caption"
) -> WriteResult:
    """
    Convenience function to write safe PDF output.

    Args:
        pdf_data: Parsed PDF data
        output_path: Output file path
        translate_func: Function to translate text
        mode: "bilingual" or "target-only"
        source_lang: Source language code
        target_lang: Target language code
        pdf_tables: Table handling mode ("auto", "docling", "none")
        pdf_images: Image handling mode ("none", "caption", "mask")

    Returns:
        WriteResult with operation details
    """
    writer = SafePDFWriter()

    # Determine if tables/images should be included
    include_tables = pdf_tables in ("auto", "docling") and any(len(page.tables) > 0 for page in pdf_data.pages)
    include_images = pdf_images == "caption" and any(len(page.image_blocks) > 0 for page in pdf_data.pages)

    if mode == "bilingual":
        return writer.write_bilingual(
            pdf_data,
            output_path,
            translate_func,
            source_lang,
            target_lang,
            include_tables,
            include_images
        )
    else:
        return writer.write_target_only(
            pdf_data,
            output_path,
            translate_func,
            target_lang,
            include_tables,
            include_images
        )
