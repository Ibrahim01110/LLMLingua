"""
TranslateProject - PDF Table Extraction and Processing
=======================================================
Extracts tables from PDF pages using docling (if available).
Provides structured table representation for translation and rendering.
"""

from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any, Union, Tuple
from pathlib import Path

import fitz  # PyMuPDF


@dataclass
class TableCell:
    """A single table cell with text content."""
    text: str
    row: int
    col: int
    rowspan: int = 1
    colspan: int = 1


@dataclass
class Table:
    """Structured table representation."""
    page_index: int
    bbox: Tuple[float, float, float, float]  # x0, y0, x1, y1
    rows: List[List[str]] = field(default_factory=list)  # rows[row][col] = cell_text
    method: str = "unknown"  # "docling", "fallback", etc.
    confidence: float = 0.0

    @property
    def num_rows(self) -> int:
        return len(self.rows)

    @property
    def num_cols(self) -> int:
        return max(len(row) for row in self.rows) if self.rows else 0

    def to_markdown(self) -> str:
        """Convert table to markdown format for debug output."""
        if not self.rows:
            return ""

        lines = []
        for i, row in enumerate(self.rows):
            # Escape pipes in cell text
            escaped_row = [cell.replace("|", "\\|") for cell in row]
            lines.append("| " + " | ".join(escaped_row) + " |")

            # Add header separator after first row
            if i == 0:
                lines.append("| " + " | ".join("---" for _ in row) + " |")

        return "\n".join(lines)

    def translate_cells(self, translate_func: callable) -> 'Table':
        """Return a new table with translated cell content, preserving invariants."""
        from src.utils.invariants import InvariantsChecker

        checker = InvariantsChecker()

        def translate_cell_preserve_invariants(cell_text: str) -> str:
            """Translate cell text while preserving invariants."""
            if not cell_text or not cell_text.strip():
                return cell_text

            # Extract all invariants
            invariants = checker.extract_invariants(cell_text)
            all_invariants = []
            for inv_list in invariants.values():
                all_invariants.extend(inv_list)

            # If no invariants, just translate
            if not all_invariants:
                return translate_func(cell_text)

            # Replace invariants with placeholders
            processed_text = cell_text
            placeholder_map = {}
            counter = 0
            for inv in all_invariants:
                if inv in processed_text:  # Avoid duplicates
                    placeholder = f"__INV_{counter}__"
                    processed_text = processed_text.replace(inv, placeholder, 1)
                    placeholder_map[placeholder] = inv
                    counter += 1

            # Translate the processed text
            translated = translate_func(processed_text)

            # Restore invariants
            for placeholder, original in placeholder_map.items():
                translated = translated.replace(placeholder, original)

            return translated

        translated_rows = []
        for row in self.rows:
            translated_row = [translate_cell_preserve_invariants(cell) for cell in row]
            translated_rows.append(translated_row)

        return Table(
            page_index=self.page_index,
            bbox=self.bbox,
            rows=translated_rows,
            method=self.method,
            confidence=self.confidence
        )


class TableExtractor:
    """
    Extracts tables from PDF pages.

    Uses docling if available, otherwise gracefully degrades.
    """

    def __init__(self):
        self.docling_available = self._check_docling()
        self.warnings = []

    def _check_docling(self) -> bool:
        """Check if docling is available."""
        try:
            import docling
            return True
        except ImportError:
            return False

    def extract_from_page(self, page: fitz.Page, page_index: int) -> List[Table]:
        """
        Extract tables from a single PDF page.

        Args:
            page: PyMuPDF page object
            page_index: Page index

        Returns:
            List of extracted tables
        """
        if not self.docling_available:
            self.warnings.append(
                f"Page {page_index + 1}: docling not installed; table extraction skipped"
            )
            return []

        try:
            return self._extract_with_docling(page, page_index)
        except Exception as e:
            self.warnings.append(
                f"Page {page_index + 1}: table extraction failed: {str(e)}"
            )
            return []

    def _extract_with_docling(self, page: fitz.Page, page_index: int) -> List[Table]:
        """Extract tables using docling."""
        # Note: This is a placeholder implementation.
        # Docling's API may require converting the page to an image or using their document parser.
        # For now, return empty list as docling integration needs proper implementation.
        # TODO: Implement proper docling table extraction
        return []

    def get_extraction_stats(self) -> Dict[str, Any]:
        """Get extraction statistics for QA report."""
        return {
            "method": "docling" if self.docling_available else "none",
            "available": self.docling_available,
            "warnings": self.warnings.copy()
        }


def extract_tables_from_pdf(pdf_path: Union[str, Path], method: str = "auto") -> List[Table]:
    """
    Extract all tables from a PDF document.

    Args:
        pdf_path: Path to PDF file
        method: Extraction method ("auto", "docling", "none")

    Returns:
        List of all tables found
    """
    if method == "none":
        return []

    extractor = TableExtractor()

    if method == "docling" and not extractor.docling_available:
        # Could raise or warn, but for now return empty
        return []

    pdf_path = Path(pdf_path)
    tables = []

    try:
        doc = fitz.open(str(pdf_path))

        for page_idx, page in enumerate(doc):
            page_tables = extractor.extract_from_page(page, page_idx)
            tables.extend(page_tables)

    except Exception:
        # If PDF can't be opened, return empty
        pass

    return tables
