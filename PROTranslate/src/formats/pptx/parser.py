"""
TranslateProject - PPTX Parser
===============================
Extracts text blocks from PowerPoint presentations.
"""

from dataclasses import dataclass, field
from typing import Optional, Iterator, Union
from pathlib import Path
from enum import Enum

from pptx import Presentation
from pptx.shapes.base import BaseShape
from pptx.shapes.autoshape import Shape
from pptx.shapes.placeholder import PlaceholderPicture
from pptx.util import Emu, Pt
from pptx.enum.shapes import MSO_SHAPE_TYPE, PP_PLACEHOLDER


class TextRole(Enum):
    """Role classification for text blocks."""
    TITLE = "title"
    SUBTITLE = "subtitle"
    BODY = "body"
    FOOTER = "footer"
    SLIDE_NUMBER = "slide_number"
    OTHER = "other"


@dataclass
class TextRun:
    """Represents a run of text with consistent formatting."""
    text: str
    font_name: Optional[str] = None
    font_size: Optional[float] = None  # in points
    bold: bool = False
    italic: bool = False
    underline: bool = False
    
    def __str__(self) -> str:
        return self.text


@dataclass
class TextBlock:
    """Represents a text block extracted from a shape."""
    shape_id: int
    slide_index: int
    role: TextRole
    text: str
    runs: list[TextRun] = field(default_factory=list)
    
    # Position and size (in EMUs - English Metric Units)
    left: int = 0
    top: int = 0
    width: int = 0
    height: int = 0
    
    # Original shape reference (not serializable)
    _shape: Optional[BaseShape] = field(default=None, repr=False)
    
    @property
    def position(self) -> tuple[int, int]:
        """Return (left, top) position."""
        return (self.left, self.top)
    
    @property
    def size(self) -> tuple[int, int]:
        """Return (width, height) size."""
        return (self.width, self.height)
    
    @property
    def bottom(self) -> int:
        """Return bottom edge position."""
        return self.top + self.height
    
    @property
    def right(self) -> int:
        """Return right edge position."""
        return self.left + self.width


@dataclass
class SlideData:
    """Represents extracted data from a single slide."""
    index: int
    width: int  # in EMUs
    height: int  # in EMUs
    text_blocks: list[TextBlock] = field(default_factory=list)
    
    @property
    def block_count(self) -> int:
        return len(self.text_blocks)


@dataclass
class PresentationData:
    """Represents extracted data from entire presentation."""
    source_path: str
    slide_width: int  # in EMUs
    slide_height: int  # in EMUs
    slides: list[SlideData] = field(default_factory=list)
    
    @property
    def slide_count(self) -> int:
        return len(self.slides)
    
    @property
    def total_text_blocks(self) -> int:
        return sum(slide.block_count for slide in self.slides)
    
    def iter_text_blocks(self) -> Iterator[TextBlock]:
        """Iterate over all text blocks in reading order."""
        for slide in self.slides:
            for block in slide.text_blocks:
                yield block


class PPTXParser:
    """
    Parser for extracting text from PowerPoint presentations.
    
    Extracts text blocks with:
    - Role classification (title, body, etc.)
    - Position and size information
    - Font formatting details
    """
    
    # Placeholder types that indicate titles
    TITLE_PLACEHOLDERS = {
        PP_PLACEHOLDER.TITLE,
        PP_PLACEHOLDER.CENTER_TITLE,
        PP_PLACEHOLDER.VERTICAL_TITLE,
    }
    
    # Placeholder types that indicate subtitles
    SUBTITLE_PLACEHOLDERS = {
        PP_PLACEHOLDER.SUBTITLE,
    }
    
    # Placeholder types to skip
    SKIP_PLACEHOLDERS = {
        PP_PLACEHOLDER.SLIDE_NUMBER,
        PP_PLACEHOLDER.DATE,
        PP_PLACEHOLDER.FOOTER,
    }
    
    def __init__(self):
        self._presentation: Optional[Presentation] = None
    
    def parse(self, file_path: Union[str, Path]) -> PresentationData:
        """
        Parse a PPTX file and extract all text blocks.
        
        Args:
            file_path: Path to the PPTX file
            
        Returns:
            PresentationData containing all extracted information
        """
        file_path = Path(file_path)
        if not file_path.exists():
            raise FileNotFoundError(f"PPTX file not found: {file_path}")
        
        self._presentation = Presentation(str(file_path))
        
        # Get slide dimensions
        slide_width = self._presentation.slide_width
        slide_height = self._presentation.slide_height
        
        data = PresentationData(
            source_path=str(file_path),
            slide_width=slide_width,
            slide_height=slide_height
        )
        
        # Process each slide
        for slide_idx, slide in enumerate(self._presentation.slides):
            slide_data = self._parse_slide(slide, slide_idx, slide_width, slide_height)
            data.slides.append(slide_data)
        
        return data
    
    def _parse_slide(self, slide, slide_index: int, width: int, height: int) -> SlideData:
        """Parse a single slide and extract text blocks."""
        slide_data = SlideData(
            index=slide_index,
            width=width,
            height=height
        )
        
        # Get shapes sorted by position (top to bottom, left to right)
        shapes = list(slide.shapes)
        shapes.sort(key=lambda s: (s.top if s.top else 0, s.left if s.left else 0))
        
        for shape in shapes:
            text_block = self._extract_text_block(shape, slide_index)
            if text_block and text_block.text.strip():
                slide_data.text_blocks.append(text_block)
        
        return slide_data
    
    def _extract_text_block(self, shape: BaseShape, slide_index: int) -> Optional[TextBlock]:
        """Extract text block from a shape if it contains text."""
        # Skip shapes without text frame
        if not shape.has_text_frame:
            return None
        
        # Get text content
        text_frame = shape.text_frame
        full_text = []
        runs = []
        
        for paragraph in text_frame.paragraphs:
            para_text = []
            for run in paragraph.runs:
                if run.text:
                    para_text.append(run.text)
                    
                    # Extract formatting
                    font = run.font
                    text_run = TextRun(
                        text=run.text,
                        font_name=font.name if font.name else None,
                        font_size=font.size.pt if font.size else None,
                        bold=font.bold if font.bold is not None else False,
                        italic=font.italic if font.italic is not None else False,
                        underline=font.underline if font.underline is not None else False,
                    )
                    runs.append(text_run)
            
            if para_text:
                full_text.append(''.join(para_text))
        
        text = '\n'.join(full_text)
        
        if not text.strip():
            return None
        
        # Determine role
        role = self._classify_role(shape)
        
        # Create text block
        block = TextBlock(
            shape_id=shape.shape_id,
            slide_index=slide_index,
            role=role,
            text=text,
            runs=runs,
            left=shape.left if shape.left else 0,
            top=shape.top if shape.top else 0,
            width=shape.width if shape.width else 0,
            height=shape.height if shape.height else 0,
            _shape=shape
        )
        
        return block
    
    def _classify_role(self, shape: BaseShape) -> TextRole:
        """Classify the role of a shape based on placeholder type and heuristics."""
        # Check if it's a placeholder
        if shape.is_placeholder:
            ph_type = shape.placeholder_format.type
            
            if ph_type in self.TITLE_PLACEHOLDERS:
                return TextRole.TITLE
            elif ph_type in self.SUBTITLE_PLACEHOLDERS:
                return TextRole.SUBTITLE
            elif ph_type == PP_PLACEHOLDER.BODY:
                return TextRole.BODY
            elif ph_type == PP_PLACEHOLDER.FOOTER:
                return TextRole.FOOTER
            elif ph_type == PP_PLACEHOLDER.SLIDE_NUMBER:
                return TextRole.SLIDE_NUMBER
        
        # Heuristic: shapes at the top with larger font are likely titles
        if shape.has_text_frame:
            text_frame = shape.text_frame
            if text_frame.paragraphs:
                first_para = text_frame.paragraphs[0]
                if first_para.runs:
                    font_size = first_para.runs[0].font.size
                    if font_size and font_size.pt >= 24:
                        # Large font at top of slide suggests title
                        if shape.top and shape.top < Emu(Pt(100).emu * 50):
                            return TextRole.TITLE
        
        return TextRole.BODY
    
    def get_presentation(self) -> Optional[Presentation]:
        """Get the underlying python-pptx Presentation object."""
        return self._presentation


def parse_pptx(file_path: Union[str, Path]) -> PresentationData:
    """
    Convenience function to parse a PPTX file.
    
    Args:
        file_path: Path to the PPTX file
        
    Returns:
        PresentationData containing all extracted information
    """
    parser = PPTXParser()
    return parser.parse(file_path)
