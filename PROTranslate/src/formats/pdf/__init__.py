"""
TranslateProject - PDF Format Module
=====================================
Provides PDF parsing, classification, and export strategies.

Strategies:
- SAFE: PDF→PDF (page-after-page bilingual or target-only rebuilt)
- REBUILD: PDF→PDF (clean rebuild without overlay)
- CONVERT_DOCX: PDF→DOCX (semantic rebuild)
- CONVERT_PPTX: PDF→PPTX (slide conversion)
"""

from .classifier import (
    PDFClassifier,
    PDFClassifierResult,
    ClassifierSignals,
    classify_pdf,
)

from .parser import (
    PDFParser,
    PDFData,
    PageData,
    ContentBlock,
    TextLine,
    TextSpan,
    BlockType,
    parse_pdf,
)

from .strategies import (
    PDFStrategy,
    PDFStrategyRouter,
    StrategyDecision,
    select_pdf_strategy,
)

from .writers import (
    SafePDFWriter,
    write_safe_pdf,
    DOCXRebuildWriter,
    write_docx_rebuild,
    PPTXConvertWriter,
    write_pptx_convert,
)

__all__ = [
    # Classifier
    "PDFClassifier",
    "PDFClassifierResult",
    "ClassifierSignals",
    "classify_pdf",
    # Parser
    "PDFParser",
    "PDFData",
    "PageData",
    "ContentBlock",
    "TextLine",
    "TextSpan",
    "BlockType",
    "parse_pdf",
    # Strategies
    "PDFStrategy",
    "PDFStrategyRouter",
    "StrategyDecision",
    "select_pdf_strategy",
    # Writers
    "SafePDFWriter",
    "write_safe_pdf",
    "DOCXRebuildWriter",
    "write_docx_rebuild",
    "PPTXConvertWriter",
    "write_pptx_convert",
]
