"""
TranslateProject - PPTX Writer
===============================
Writes translated text back to PowerPoint presentations.
Handles bilingual and target-only modes with overflow management.
"""

from dataclasses import dataclass, field
from typing import Optional, Union
from pathlib import Path
from enum import Enum
from copy import deepcopy

from pptx import Presentation
from pptx.util import Emu, Pt, Inches
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.dml.color import RGBColor

from .parser import PresentationData, TextBlock, TextRole
from ...core.translator import BaseTranslator, TranslationDirection
from ...utils.rtl import prepare_for_pptx, contains_arabic
from ...utils.invariants import check_invariants, InvariantCheckResult


class OutputMode(Enum):
    """Output mode for translation."""
    BILINGUAL = "bilingual"
    TARGET_ONLY = "target-only"


@dataclass
class OverflowEvent:
    """Records an overflow event during writing."""
    slide_index: int
    shape_id: int
    original_text: str
    translated_text: str
    fallback_used: str
    details: str = ""


@dataclass
class WriteResult:
    """Result of writing operation."""
    success: bool
    output_path: str
    slides_processed: int = 0
    blocks_translated: int = 0
    overflow_events: list[OverflowEvent] = field(default_factory=list)
    invariant_checks: list[InvariantCheckResult] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


class PPTXWriter:
    """
    Writer for creating translated PowerPoint presentations.
    
    Supports:
    - Bilingual mode: source + translation in same/adjacent textbox
    - Target-only mode: translation replaces source
    - Overflow handling with font reduction and fallback textboxes
    - RTL support for Arabic text
    """
    
    # Font size limits
    MIN_FONT_SIZE_PT = 8
    FONT_REDUCTION_STEP_PT = 2
    
    # Spacing adjustments
    MIN_LINE_SPACING = 0.8
    
    # Fallback textbox settings
    FALLBACK_BOX_MARGIN = Inches(0.1)
    
    def __init__(
        self,
        translator: BaseTranslator,
        direction: TranslationDirection,
        mode: OutputMode = OutputMode.BILINGUAL
    ):
        """
        Initialize the writer.
        
        Args:
            translator: Translator instance to use
            direction: Translation direction
            mode: Output mode (bilingual or target-only)
        """
        self.translator = translator
        self.direction = direction
        self.mode = mode
        self._target_is_arabic = direction == TranslationDirection.EN2AR
    
    def write(
        self,
        presentation_data: PresentationData,
        output_path: Union[str, Path]
    ) -> WriteResult:
        """
        Write translated presentation to file.
        
        Args:
            presentation_data: Parsed presentation data
            output_path: Path for output file
            
        Returns:
            WriteResult with operation details
        """
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        result = WriteResult(
            success=False,
            output_path=str(output_path)
        )
        
        try:
            # Load the original presentation
            prs = Presentation(presentation_data.source_path)
            
            # Process each slide
            for slide_idx, slide in enumerate(prs.slides):
                slide_data = presentation_data.slides[slide_idx]
                self._process_slide(slide, slide_data, result)
                result.slides_processed += 1
            
            # Save the presentation
            prs.save(str(output_path))
            result.success = True
            
        except Exception as e:
            result.errors.append(f"Failed to write presentation: {str(e)}")
            result.success = False
        
        return result
    
    def _process_slide(self, slide, slide_data, result: WriteResult):
        """Process a single slide, translating all text blocks."""
        # Build shape lookup by ID
        shape_lookup = {shape.shape_id: shape for shape in slide.shapes}
        
        for block in slide_data.text_blocks:
            shape = shape_lookup.get(block.shape_id)
            if not shape or not shape.has_text_frame:
                continue
            
            # Skip slide numbers and footers
            if block.role in (TextRole.SLIDE_NUMBER, TextRole.FOOTER):
                continue
            
            # Translate the text
            translated = self.translator.translate(block.text, self.direction)
            
            # Check invariants
            inv_check = check_invariants(block.text, translated)
            result.invariant_checks.append(inv_check)
            
            # Apply RTL processing if target is Arabic
            if self._target_is_arabic:
                translated = prepare_for_pptx(translated, target_is_arabic=True)
            
            # Write based on mode
            if self.mode == OutputMode.BILINGUAL:
                overflow = self._write_bilingual(
                    slide, shape, block, translated, slide_data
                )
            else:
                overflow = self._write_target_only(shape, block, translated)
            
            if overflow:
                result.overflow_events.append(overflow)
            
            result.blocks_translated += 1
    
    def _write_bilingual(
        self,
        slide,
        shape,
        block: TextBlock,
        translated: str,
        slide_data
    ) -> Optional[OverflowEvent]:
        """
        Write bilingual content (source + translation).
        
        Strategy:
        1. Try to fit both in original textbox
        2. If overflow, reduce font size
        3. If still overflow, create fallback textbox below
        """
        text_frame = shape.text_frame
        original_text = block.text
        
        # Combine source and translation
        bilingual_text = f"{original_text}\n\n{translated}"
        
        # Try to fit in original textbox
        if self._try_fit_text(text_frame, bilingual_text, block):
            return None
        
        # Try with reduced font
        if self._try_fit_with_reduced_font(text_frame, bilingual_text, block):
            return OverflowEvent(
                slide_index=block.slide_index,
                shape_id=block.shape_id,
                original_text=original_text,
                translated_text=translated,
                fallback_used="font_reduction",
                details="Reduced font size to fit bilingual content"
            )
        
        # Fallback: Keep original in shape, add translation in new textbox
        self._set_text_content(text_frame, original_text, block)
        
        # Create fallback textbox below
        fallback_created = self._create_fallback_textbox(
            slide, shape, block, translated, slide_data
        )
        
        if fallback_created:
            return OverflowEvent(
                slide_index=block.slide_index,
                shape_id=block.shape_id,
                original_text=original_text,
                translated_text=translated,
                fallback_used="new_textbox",
                details="Created new textbox below original for translation"
            )
        else:
            return OverflowEvent(
                slide_index=block.slide_index,
                shape_id=block.shape_id,
                original_text=original_text,
                translated_text=translated,
                fallback_used="truncated",
                details="Could not fit translation, kept original only"
            )
    
    def _write_target_only(
        self,
        shape,
        block: TextBlock,
        translated: str
    ) -> Optional[OverflowEvent]:
        """
        Write target-only content (translation replaces source).
        
        Strategy:
        1. Replace text with translation
        2. If overflow, reduce font size
        """
        text_frame = shape.text_frame
        
        # Try to fit translation
        if self._try_fit_text(text_frame, translated, block):
            return None
        
        # Try with reduced font
        if self._try_fit_with_reduced_font(text_frame, translated, block):
            return OverflowEvent(
                slide_index=block.slide_index,
                shape_id=block.shape_id,
                original_text=block.text,
                translated_text=translated,
                fallback_used="font_reduction",
                details="Reduced font size to fit translation"
            )
        
        # Force fit with minimum font
        self._set_text_content(text_frame, translated, block, force_min_font=True)
        
        return OverflowEvent(
            slide_index=block.slide_index,
            shape_id=block.shape_id,
            original_text=block.text,
            translated_text=translated,
            fallback_used="min_font",
            details="Used minimum font size, may still overflow"
        )
    
    def _try_fit_text(self, text_frame, text: str, block: TextBlock) -> bool:
        """
        Try to fit text in textbox without modifications.
        
        Returns True if text fits, False otherwise.
        """
        # For MVP, we assume text fits if it's not significantly longer
        # A more sophisticated check would measure actual rendered size
        original_len = len(block.text)
        new_len = len(text)
        
        # Heuristic: if new text is less than 2x original, assume it fits
        if new_len <= original_len * 2:
            self._set_text_content(text_frame, text, block)
            return True
        
        return False
    
    def _try_fit_with_reduced_font(
        self,
        text_frame,
        text: str,
        block: TextBlock
    ) -> bool:
        """
        Try to fit text by reducing font size.
        
        Returns True if text fits with reduced font, False otherwise.
        """
        # Get current font size
        current_size = None
        if block.runs and block.runs[0].font_size:
            current_size = block.runs[0].font_size
        else:
            current_size = 12  # Default
        
        # Calculate required reduction
        original_len = len(block.text)
        new_len = len(text)
        ratio = new_len / max(original_len, 1)
        
        # Estimate new font size
        new_size = current_size / (ratio ** 0.5)  # Square root for area scaling
        
        if new_size >= self.MIN_FONT_SIZE_PT:
            self._set_text_content(text_frame, text, block, font_size=new_size)
            return True
        
        return False
    
    def _set_text_content(
        self,
        text_frame,
        text: str,
        block: TextBlock,
        font_size: Optional[float] = None,
        force_min_font: bool = False
    ):
        """Set text content in a text frame, preserving formatting where possible."""
        # Clear existing content
        text_frame.clear()
        
        # Add new paragraph
        p = text_frame.paragraphs[0]
        run = p.add_run()
        run.text = text
        
        # Apply font settings
        if font_size:
            run.font.size = Pt(font_size)
        elif force_min_font:
            run.font.size = Pt(self.MIN_FONT_SIZE_PT)
        elif block.runs and block.runs[0].font_size:
            run.font.size = Pt(block.runs[0].font_size)
        
        # Copy formatting from original if available
        if block.runs:
            original_run = block.runs[0]
            if original_run.font_name:
                run.font.name = original_run.font_name
            run.font.bold = original_run.bold
            run.font.italic = original_run.italic
        
        # Set RTL alignment for Arabic
        if self._target_is_arabic and contains_arabic(text):
            p.alignment = PP_ALIGN.RIGHT
    
    def _create_fallback_textbox(
        self,
        slide,
        original_shape,
        block: TextBlock,
        translated: str,
        slide_data
    ) -> bool:
        """
        Create a fallback textbox below the original shape.
        
        Returns True if textbox was created successfully.
        """
        # Calculate position for new textbox
        new_top = block.bottom + self.FALLBACK_BOX_MARGIN
        
        # Check if there's room on the slide
        slide_height = slide_data.height
        available_height = slide_height - new_top - self.FALLBACK_BOX_MARGIN
        
        if available_height < Inches(0.5):
            # Not enough room
            return False
        
        # Create new textbox
        try:
            new_height = min(block.height, available_height)
            textbox = slide.shapes.add_textbox(
                block.left,
                new_top,
                block.width,
                new_height
            )
            
            # Set text content
            tf = textbox.text_frame
            tf.word_wrap = True
            p = tf.paragraphs[0]
            run = p.add_run()
            run.text = translated
            
            # Apply formatting
            if block.runs and block.runs[0].font_size:
                # Use slightly smaller font for translation
                font_size = max(block.runs[0].font_size - 2, self.MIN_FONT_SIZE_PT)
                run.font.size = Pt(font_size)
            
            # Set RTL alignment for Arabic
            if self._target_is_arabic:
                p.alignment = PP_ALIGN.RIGHT
            
            return True
            
        except Exception:
            return False


def write_pptx(
    presentation_data: PresentationData,
    output_path: Union[str, Path],
    translator: BaseTranslator,
    direction: TranslationDirection,
    mode: OutputMode = OutputMode.BILINGUAL
) -> WriteResult:
    """
    Convenience function to write a translated PPTX.
    
    Args:
        presentation_data: Parsed presentation data
        output_path: Path for output file
        translator: Translator instance
        direction: Translation direction
        mode: Output mode
        
    Returns:
        WriteResult with operation details
    """
    writer = PPTXWriter(translator, direction, mode)
    return writer.write(presentation_data, output_path)
