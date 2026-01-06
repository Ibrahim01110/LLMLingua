"""
TranslateProject - PPTX Format Module
======================================
PowerPoint parsing and writing functionality.
"""

from .parser import (
    PPTXParser,
    PresentationData,
    SlideData,
    TextBlock,
    TextRun,
    TextRole,
    parse_pptx
)

from .writer import (
    PPTXWriter,
    WriteResult,
    OverflowEvent,
    OutputMode,
    write_pptx
)

__all__ = [
    # Parser
    "PPTXParser",
    "PresentationData",
    "SlideData",
    "TextBlock",
    "TextRun",
    "TextRole",
    "parse_pptx",
    # Writer
    "PPTXWriter",
    "WriteResult",
    "OverflowEvent",
    "OutputMode",
    "write_pptx"
]
