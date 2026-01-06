"""
TranslateProject - PDF Strategy Tests
======================================
Tests for PDF export strategy layer including:
- Classifier behavior (text-based vs scanned-like)
- Strategy selection (AUTO routing)
- Safe PDF output (bilingual doubles page count)
- DOCX conversion
- PPTX conversion
- CLI extension validation
- QA report updates
"""

import pytest
import sys
import json
import tempfile
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

import fitz  # PyMuPDF

from src.formats.pdf.classifier import PDFClassifier, classify_pdf, PDFClassifierResult
from src.formats.pdf.parser import PDFParser, parse_pdf
from src.formats.pdf.strategies import (
    PDFStrategy, PDFStrategyRouter, select_pdf_strategy, StrategyDecision
)
from src.formats.pdf.writers.safe_pdf import SafePDFWriter, write_safe_pdf
from src.formats.pdf.writers.pptx_convert import PPTXConvertWriter, write_pptx_convert
from src.qa.report import QAReportManager, create_report_manager
from src.formats.pdf.tables import Table, TableExtractor
from src.formats.pdf.images import ImageInfo, ImageCaptioner, ImageMasker, InpaintingProvider


# =============================================================================
# Test Fixtures
# =============================================================================

@pytest.fixture
def temp_dir():
    """Create a temporary directory for test outputs."""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield Path(tmpdir)


@pytest.fixture
def text_based_pdf(temp_dir):
    """Create a text-based PDF for testing."""
    pdf_path = temp_dir / "text_based.pdf"
    
    doc = fitz.open()
    
    # Page 1
    page = doc.new_page(width=612, height=792)
    page.insert_text((72, 100), "Sample Document Title", fontsize=24)
    page.insert_text((72, 150), "This is a paragraph of text for testing.", fontsize=11)
    page.insert_text((72, 170), "It contains multiple lines of content.", fontsize=11)
    page.insert_text((72, 190), "Numbers like 42.5% and $1,234 should be preserved.", fontsize=11)
    
    # Page 2
    page2 = doc.new_page(width=612, height=792)
    page2.insert_text((72, 100), "Chapter 2", fontsize=18)
    page2.insert_text((72, 140), "More content on the second page.", fontsize=11)
    page2.insert_text((72, 160), "This tests multi-page handling.", fontsize=11)
    
    doc.save(str(pdf_path))
    doc.close()
    
    return pdf_path


@pytest.fixture
def slide_like_pdf(temp_dir):
    """Create a slide-like PDF (landscape, low word density but enough text to not be scanned)."""
    pdf_path = temp_dir / "slide_like.pdf"
    
    doc = fitz.open()
    
    # Slide 1 - landscape with enough text
    page = doc.new_page(width=792, height=612)
    page.insert_text((100, 150), "Presentation Title Goes Here", fontsize=36)
    page.insert_text((100, 220), "A Subtitle for the Presentation", fontsize=18)
    page.insert_text((100, 280), "Presented by: Author Name", fontsize=14)
    page.insert_text((100, 320), "Date: January 2024", fontsize=14)
    
    # Slide 2 - content slide
    page2 = doc.new_page(width=792, height=612)
    page2.insert_text((50, 80), "Key Points Overview", fontsize=28)
    page2.insert_text((70, 150), "• First important point to discuss", fontsize=18)
    page2.insert_text((70, 200), "• Second important point to cover", fontsize=18)
    page2.insert_text((70, 250), "• Third important point for review", fontsize=18)
    page2.insert_text((70, 300), "• Fourth important point summary", fontsize=18)
    page2.insert_text((70, 380), "Additional notes and context here", fontsize=14)
    
    doc.save(str(pdf_path))
    doc.close()
    
    return pdf_path


@pytest.fixture
def scanned_like_pdf(temp_dir):
    """Create a PDF that simulates a scanned document (minimal text, large images)."""
    pdf_path = temp_dir / "scanned_like.pdf"
    
    doc = fitz.open()
    
    # Page with minimal text and large rectangle (simulating image)
    page = doc.new_page(width=612, height=792)
    rect = fitz.Rect(50, 50, 562, 742)
    page.draw_rect(rect, color=(0.9, 0.9, 0.9), fill=(0.95, 0.95, 0.95))
    # Very minimal text
    page.insert_text((60, 70), ".", fontsize=1)
    
    # Page 2
    page2 = doc.new_page(width=612, height=792)
    rect2 = fitz.Rect(50, 50, 562, 742)
    page2.draw_rect(rect2, color=(0.9, 0.9, 0.9), fill=(0.95, 0.95, 0.95))
    
    doc.save(str(pdf_path))
    doc.close()
    
    return pdf_path


@pytest.fixture
def mock_translate_func():
    """Create a mock translation function."""
    def translate(text: str) -> str:
        # Simple mock: prefix with [AR] to simulate translation
        return f"[AR] {text}"
    return translate


# =============================================================================
# Classifier Tests
# =============================================================================

class TestPDFClassifier:
    """Tests for PDF document classifier."""
    
    def test_classify_text_based_pdf(self, text_based_pdf):
        """Text-based PDF should not be detected as scanned."""
        result = classify_pdf(text_based_pdf)
        
        assert isinstance(result, PDFClassifierResult)
        assert result.is_scanned is False
        assert result.signals.total_pages == 2
        assert result.signals.avg_chars_per_page > 50  # Has substantial text
        assert len(result.confidence_notes) > 0
    
    def test_classify_slide_like_pdf(self, slide_like_pdf):
        """Slide-like PDF should be detected as slide-like."""
        result = classify_pdf(slide_like_pdf)
        
        assert isinstance(result, PDFClassifierResult)
        assert result.is_scanned is False
        # Slide-like detection based on aspect ratio and word density
        assert result.signals.avg_aspect_ratio > 1.0  # Landscape
        assert result.signals.avg_words_per_page < 200  # Low word density
    
    def test_classify_scanned_like_pdf(self, scanned_like_pdf):
        """Scanned-like PDF should be detected as scanned."""
        result = classify_pdf(scanned_like_pdf)
        
        assert isinstance(result, PDFClassifierResult)
        assert result.is_scanned is True
        assert result.signals.avg_chars_per_page < 50  # Very low text
        assert "scanned" in " ".join(result.confidence_notes).lower()
    
    def test_classifier_signals_populated(self, text_based_pdf):
        """Classifier should populate all signal fields."""
        result = classify_pdf(text_based_pdf)
        
        signals = result.signals
        assert signals.total_pages > 0
        assert signals.total_text_chars > 0
        assert signals.avg_chars_per_page > 0
        assert signals.text_coverage_ratio >= 0
        assert signals.avg_page_width > 0
        assert signals.avg_page_height > 0
    
    def test_classifier_to_dict(self, text_based_pdf):
        """Classifier result should convert to dict for QA report."""
        result = classify_pdf(text_based_pdf)
        
        result_dict = result.to_dict()
        
        assert "is_scanned" in result_dict
        assert "is_slide_like" in result_dict
        assert "signals" in result_dict
        assert "confidence_notes" in result_dict


# =============================================================================
# Parser Tests
# =============================================================================

class TestPDFParser:
    """Tests for PDF parser."""
    
    def test_parse_text_based_pdf(self, text_based_pdf):
        """Parser should extract text blocks from PDF."""
        pdf_data = parse_pdf(text_based_pdf)
        
        assert pdf_data.page_count == 2
        assert pdf_data.total_text_blocks > 0
        assert pdf_data.total_text_chars > 0
    
    def test_parse_extraction_stats(self, text_based_pdf):
        """Parser should provide extraction statistics."""
        pdf_data = parse_pdf(text_based_pdf)
        
        stats = pdf_data.get_extraction_stats()
        
        assert "pages" in stats
        assert "blocks" in stats
        assert "text_blocks" in stats
        assert "text_chars" in stats
        assert "images_detected" in stats
    
    def test_parse_page_data(self, text_based_pdf):
        """Parser should extract page-level data."""
        pdf_data = parse_pdf(text_based_pdf)
        
        for page in pdf_data.pages:
            assert page.width > 0
            assert page.height > 0
            assert len(page.blocks) >= 0
    
    def test_parse_text_blocks_have_content(self, text_based_pdf):
        """Text blocks should have extractable text."""
        pdf_data = parse_pdf(text_based_pdf)
        
        text_found = False
        for block in pdf_data.iter_text_blocks():
            if block.text.strip():
                text_found = True
                break
        
        assert text_found, "Should find at least one text block with content"


# =============================================================================
# Strategy Router Tests
# =============================================================================

class TestPDFStrategyRouter:
    """Tests for PDF strategy selection."""
    
    def test_explicit_safe_strategy(self, text_based_pdf):
        """Explicit safe strategy should be honored."""
        classifier_result = classify_pdf(text_based_pdf)
        
        decision = select_pdf_strategy(
            classifier_result,
            PDFStrategy.SAFE,
            output_mode="bilingual"
        )
        
        assert decision.selected_strategy == PDFStrategy.SAFE
        assert "explicitly requested" in decision.reason.lower()
    
    def test_explicit_convert_docx_strategy(self, text_based_pdf):
        """Explicit convert-docx strategy should be honored."""
        classifier_result = classify_pdf(text_based_pdf)
        
        decision = select_pdf_strategy(
            classifier_result,
            PDFStrategy.CONVERT_DOCX,
            output_mode="target-only"
        )
        
        assert decision.selected_strategy == PDFStrategy.CONVERT_DOCX
    
    def test_auto_scanned_forces_safe(self, scanned_like_pdf):
        """AUTO mode should force SAFE for scanned PDFs."""
        classifier_result = classify_pdf(scanned_like_pdf)
        
        decision = select_pdf_strategy(
            classifier_result,
            PDFStrategy.AUTO,
            output_mode="bilingual"
        )
        
        assert decision.selected_strategy == PDFStrategy.SAFE
        assert len(decision.warnings) > 0
        assert any("scanned" in w.lower() or "ocr" in w.lower() for w in decision.warnings)
    
    def test_auto_text_based_bilingual(self, text_based_pdf):
        """AUTO mode for text-based PDF in bilingual should prefer SAFE."""
        classifier_result = classify_pdf(text_based_pdf)
        
        decision = select_pdf_strategy(
            classifier_result,
            PDFStrategy.AUTO,
            output_mode="bilingual",
            prefer_editability=False
        )
        
        assert decision.selected_strategy == PDFStrategy.SAFE
    
    def test_auto_with_editability_preference(self, text_based_pdf):
        """AUTO mode with editability preference should choose CONVERT_DOCX."""
        classifier_result = classify_pdf(text_based_pdf)
        
        decision = select_pdf_strategy(
            classifier_result,
            PDFStrategy.AUTO,
            output_mode="target-only",
            prefer_editability=True
        )
        
        assert decision.selected_strategy == PDFStrategy.CONVERT_DOCX
    
    def test_strategy_decision_to_dict(self, text_based_pdf):
        """Strategy decision should convert to dict for QA report."""
        classifier_result = classify_pdf(text_based_pdf)
        
        decision = select_pdf_strategy(
            classifier_result,
            PDFStrategy.SAFE,
            output_mode="bilingual"
        )
        
        decision_dict = decision.to_dict()
        
        assert "selected_strategy" in decision_dict
        assert "reason" in decision_dict
        assert "warnings" in decision_dict
    
    def test_non_slide_pptx_warning(self, text_based_pdf):
        """Converting non-slide PDF to PPTX should warn."""
        classifier_result = classify_pdf(text_based_pdf)
        
        decision = select_pdf_strategy(
            classifier_result,
            PDFStrategy.CONVERT_PPTX,
            output_mode="target-only"
        )
        
        assert decision.selected_strategy == PDFStrategy.CONVERT_PPTX
        assert len(decision.warnings) > 0
        assert any("slide" in w.lower() for w in decision.warnings)


# =============================================================================
# Safe PDF Writer Tests
# =============================================================================

class TestSafePDFWriter:
    """Tests for Safe PDF writer."""
    
    def test_safe_bilingual_doubles_pages(self, text_based_pdf, temp_dir, mock_translate_func):
        """Bilingual safe output should double the page count."""
        pdf_data = parse_pdf(text_based_pdf)
        output_path = temp_dir / "bilingual_output.pdf"
        
        result = write_safe_pdf(
            pdf_data,
            output_path,
            mock_translate_func,
            mode="bilingual",
            source_lang="en",
            target_lang="ar"
        )
        
        assert result.success is True
        assert output_path.exists()
        
        # Check page count doubled
        with fitz.open(str(output_path)) as output_doc:
            assert len(output_doc) == pdf_data.page_count * 2
    
    def test_safe_target_only_same_pages(self, text_based_pdf, temp_dir, mock_translate_func):
        """Target-only safe output should have same page count."""
        pdf_data = parse_pdf(text_based_pdf)
        output_path = temp_dir / "target_only_output.pdf"
        
        result = write_safe_pdf(
            pdf_data,
            output_path,
            mock_translate_func,
            mode="target_only",
            source_lang="en",
            target_lang="ar"
        )
        
        assert result.success is True
        assert output_path.exists()
        
        # Check page count same
        with fitz.open(str(output_path)) as output_doc:
            assert len(output_doc) == pdf_data.page_count
    
    def test_safe_write_result_stats(self, text_based_pdf, temp_dir, mock_translate_func):
        """Write result should include statistics."""
        pdf_data = parse_pdf(text_based_pdf)
        output_path = temp_dir / "stats_output.pdf"
        
        result = write_safe_pdf(
            pdf_data,
            output_path,
            mock_translate_func,
            mode="bilingual"
        )
        
        assert result.source_pages == pdf_data.page_count
        assert result.blocks_processed > 0
        assert result.pages_written > 0


# =============================================================================
# PPTX Convert Writer Tests
# =============================================================================

class TestPPTXConvertWriter:
    """Tests for PPTX conversion writer."""
    
    def test_pptx_slide_count_equals_page_count(self, text_based_pdf, temp_dir, mock_translate_func):
        """PPTX output should have slide count equal to PDF page count."""
        pdf_data = parse_pdf(text_based_pdf)
        output_path = temp_dir / "converted.pptx"
        
        result = write_pptx_convert(
            pdf_data,
            output_path,
            mock_translate_func,
            mode="target_only",
            source_lang="en",
            target_lang="ar"
        )
        
        assert result.success is True
        assert output_path.exists()
        assert result.slides_written == pdf_data.page_count
    
    def test_pptx_bilingual_output(self, text_based_pdf, temp_dir, mock_translate_func):
        """PPTX bilingual output should work."""
        pdf_data = parse_pdf(text_based_pdf)
        output_path = temp_dir / "bilingual.pptx"
        
        result = write_pptx_convert(
            pdf_data,
            output_path,
            mock_translate_func,
            mode="bilingual",
            source_lang="en",
            target_lang="ar"
        )
        
        assert result.success is True
        assert output_path.exists()


# =============================================================================
# QA Report Tests
# =============================================================================

class TestQAReportPDFExtensions:
    """Tests for QA report PDF extensions."""
    
    def test_qa_report_pdf_classifier_fields(self, temp_dir):
        """QA report should include PDF classifier fields."""
        report_path = temp_dir / "qa_report.json"
        qa_manager = QAReportManager(report_path)
        
        qa_manager.start_processing(
            input_file="test.pdf",
            output_file="output.pdf",
            direction="en2ar",
            mode="bilingual",
            format_type="pdf"
        )
        
        qa_manager.update_pdf_classifier(
            is_scanned=False,
            is_slide_like=False,
            signals={"total_pages": 2, "avg_chars_per_page": 500},
            confidence_notes=["Text-based PDF detected"]
        )
        
        qa_manager.finalize()
        qa_manager.save()
        
        # Load and verify
        with open(report_path) as f:
            report = json.load(f)
        
        assert "pdf_summary" in report
        assert "classifier" in report["pdf_summary"]
        assert report["pdf_summary"]["classifier"]["is_scanned"] is False
    
    def test_qa_report_pdf_strategy_fields(self, temp_dir):
        """QA report should include PDF strategy fields."""
        report_path = temp_dir / "qa_report.json"
        qa_manager = QAReportManager(report_path)
        
        qa_manager.start_processing(
            input_file="test.pdf",
            output_file="output.pdf",
            direction="en2ar",
            mode="bilingual",
            format_type="pdf"
        )
        
        qa_manager.update_pdf_strategy(
            selected_strategy="safe",
            strategy_reason="AUTO: Text-based PDF, using safe strategy",
            original_request="auto",
            fallback_used=False
        )
        
        qa_manager.finalize()
        qa_manager.save()
        
        # Load and verify
        with open(report_path) as f:
            report = json.load(f)
        
        assert "pdf_summary" in report
        assert "strategy" in report["pdf_summary"]
        assert report["pdf_summary"]["strategy"]["selected_strategy"] == "safe"
    
    def test_qa_report_extraction_stats(self, temp_dir):
        """QA report should include extraction statistics."""
        report_path = temp_dir / "qa_report.json"
        qa_manager = QAReportManager(report_path)
        
        qa_manager.start_processing(
            input_file="test.pdf",
            output_file="output.pdf",
            direction="en2ar",
            mode="bilingual",
            format_type="pdf"
        )
        
        qa_manager.update_pdf_extraction_stats(
            pages=2,
            blocks=10,
            text_blocks=8,
            text_chars=1000,
            images_detected=2
        )
        
        qa_manager.finalize()
        qa_manager.save()
        
        # Load and verify
        with open(report_path) as f:
            report = json.load(f)
        
        assert "pdf_summary" in report
        assert "extraction_stats" in report["pdf_summary"]
        assert report["pdf_summary"]["extraction_stats"]["pages"] == 2
        assert report["pdf_summary"]["extraction_stats"]["text_chars"] == 1000


# =============================================================================
# CLI Validation Tests
# =============================================================================

class TestCLIValidation:
    """Tests for CLI extension validation."""
    
    def test_pdf_output_extension_validation_safe(self):
        """Safe strategy should require .pdf extension."""
        from src.cli.translate import validate_pdf_output_extension, PDFStrategyChoice
        
        is_valid, error = validate_pdf_output_extension(
            PDFStrategyChoice.safe,
            Path("output.pdf")
        )
        assert is_valid is True
        
        is_valid, error = validate_pdf_output_extension(
            PDFStrategyChoice.safe,
            Path("output.docx")
        )
        assert is_valid is False
        assert "does not match" in error
    
    def test_pdf_output_extension_validation_docx(self):
        """Convert-docx strategy should require .docx extension."""
        from src.cli.translate import validate_pdf_output_extension, PDFStrategyChoice
        
        is_valid, error = validate_pdf_output_extension(
            PDFStrategyChoice.convert_docx,
            Path("output.docx")
        )
        assert is_valid is True
        
        is_valid, error = validate_pdf_output_extension(
            PDFStrategyChoice.convert_docx,
            Path("output.pdf")
        )
        assert is_valid is False
    
    def test_pdf_output_extension_validation_pptx(self):
        """Convert-pptx strategy should require .pptx extension."""
        from src.cli.translate import validate_pdf_output_extension, PDFStrategyChoice
        
        is_valid, error = validate_pdf_output_extension(
            PDFStrategyChoice.convert_pptx,
            Path("output.pptx")
        )
        assert is_valid is True
        
        is_valid, error = validate_pdf_output_extension(
            PDFStrategyChoice.convert_pptx,
            Path("output.pdf")
        )
        assert is_valid is False
    
    def test_get_pdf_output_extension(self):
        """Should return correct extension for each strategy."""
        from src.cli.translate import get_pdf_output_extension, PDFStrategyChoice
        
        assert get_pdf_output_extension(PDFStrategyChoice.safe) == ".pdf"
        assert get_pdf_output_extension(PDFStrategyChoice.rebuild) == ".pdf"
        assert get_pdf_output_extension(PDFStrategyChoice.auto) == ".pdf"
        assert get_pdf_output_extension(PDFStrategyChoice.convert_docx) == ".docx"
        assert get_pdf_output_extension(PDFStrategyChoice.convert_pptx) == ".pptx"


# =============================================================================
# Integration Tests
# =============================================================================

class TestPDFIntegration:
    """Integration tests for complete PDF workflow."""
    
    def test_full_safe_bilingual_workflow(self, text_based_pdf, temp_dir, mock_translate_func):
        """Test complete workflow: classify -> parse -> write safe bilingual."""
        output_path = temp_dir / "integration_bilingual.pdf"
        
        # Step 1: Classify
        classifier_result = classify_pdf(text_based_pdf)
        assert classifier_result.is_scanned is False
        
        # Step 2: Select strategy
        decision = select_pdf_strategy(
            classifier_result,
            PDFStrategy.AUTO,
            output_mode="bilingual"
        )
        assert decision.selected_strategy == PDFStrategy.SAFE
        
        # Step 3: Parse
        pdf_data = parse_pdf(text_based_pdf)
        assert pdf_data.page_count > 0
        
        # Step 4: Write
        result = write_safe_pdf(
            pdf_data,
            output_path,
            mock_translate_func,
            mode="bilingual"
        )
        
        assert result.success is True
        assert output_path.exists()
        
        # Verify output
        with fitz.open(str(output_path)) as doc:
            assert len(doc) == pdf_data.page_count * 2
    
    def test_full_pptx_conversion_workflow(self, slide_like_pdf, temp_dir, mock_translate_func):
        """Test complete workflow: classify -> parse -> write PPTX."""
        output_path = temp_dir / "integration_slides.pptx"
        
        # Step 1: Classify
        classifier_result = classify_pdf(slide_like_pdf)
        
        # Step 2: Parse
        pdf_data = parse_pdf(slide_like_pdf)
        
        # Step 3: Write PPTX
        result = write_pptx_convert(
            pdf_data,
            output_path,
            mock_translate_func,
            mode="target_only"
        )
        
        assert result.success is True
        assert output_path.exists()
        assert result.slides_written == pdf_data.page_count


# =============================================================================
# Table Tests
# =============================================================================

class TestPDFTables:
    """Tests for PDF table extraction and translation."""

    def test_table_creation_and_translation(self):
        """Test creating a table and translating its cells."""
        # Create a synthetic table
        rows = [
            ["Name", "Age", "City"],
            ["John", "25", "NYC"],
            ["Jane", "30", "LA"]
        ]
        table = Table(page_index=0, rows=rows, bbox=(100, 200, 400, 300))

        # Test markdown output
        markdown = table.to_markdown()
        assert "| Name | Age | City |" in markdown
        assert "| John | 25 | NYC |" in markdown

        # Test translation
        def mock_translate(text: str) -> str:
            return f"[TR] {text}"

        translated_table = table.translate_cells(mock_translate)

        # Check that cells are translated
        assert translated_table.rows[1][0] == "[TR] John"
        assert translated_table.rows[1][1] == "25"  # Numbers preserved
        assert translated_table.rows[1][2] == "[TR] NYC"

    def test_table_structure_preservation(self):
        """Test that table structure is preserved after translation."""
        rows = [
            ["A", "B", "C"],
            ["1", "2", "3"],
            ["X", "Y", "Z"]
        ]
        original_table = Table(page_index=0, rows=rows, bbox=(0, 0, 100, 100))

        def mock_translate(text: str) -> str:
            return text.upper()

        translated_table = original_table.translate_cells(mock_translate)

        # Same number of rows and columns
        assert len(translated_table.rows) == len(original_table.rows)
        assert all(len(row) == len(original_table.rows[0]) for row in translated_table.rows)

        # Structure preserved
        assert translated_table.rows[0] == ["A", "B", "C"]  # Headers not translated
        assert translated_table.rows[1] == ["1", "2", "3"]  # Numbers not translated
        assert translated_table.rows[2] == ["X", "Y", "Z"]  # Already upper

    def test_table_extractor_fallback(self):
        """Test table extractor gracefully handles missing docling."""
        extractor = TableExtractor()

        # Mock a PDF path (doesn't need to exist for this test)
        pdf_path = "nonexistent.pdf"

        # Should not crash, should return empty list
        tables = extractor.extract_tables(pdf_path)
        assert tables == []


# =============================================================================
# Image Tests
# =============================================================================

class TestPDFImages:
    """Tests for PDF image detection and captioning."""

    def test_image_info_creation(self):
        """Test creating ImageInfo objects."""
        from src.formats.pdf.images import ImageInfo

        info = ImageInfo(
            page_index=0,
            bbox=(100, 200, 300, 400),
            image_index=1,
            width=200,
            height=200
        )

        assert info.page_index == 0
        assert info.bbox == (100, 200, 300, 400)
        assert info.image_index == 1
        assert info.width == 200
        assert info.height == 200

    def test_image_captioner_creation(self):
        """Test creating ImageCaptioner."""
        from src.formats.pdf.images import ImageCaptioner

        def mock_translate(text: str) -> str:
            return f"[AR] {text}"

        captioner = ImageCaptioner(mock_translate)

        # Test caption generation
        info = ImageInfo(
            page_index=0,
            bbox=(100, 200, 300, 400),
            image_index=1,
            width=200,
            height=200
        )

        caption = captioner.generate_caption(info)
        assert "[AR]" in caption  # Should use the translate function

    def test_image_masker_creation(self):
        """Test creating ImageMasker."""
        from src.formats.pdf.images import ImageMasker
        import numpy as np

        masker = ImageMasker()

        # Create a test image
        image = np.ones((100, 100, 3), dtype=np.uint8) * 255  # White image
        bbox = (25, 25, 75, 75)  # Center region

        masked_image, mask = masker.make_mask(image, bbox)

        # Check that mask is created
        assert mask.shape == image.shape[:2]
        assert masked_image.shape == image.shape

        # Check that bbox area is masked (black)
        assert np.all(masked_image[25:75, 25:75] == 0)  # Should be black

    def test_inpainting_provider_stub(self):
        """Test InpaintingProvider raises NotImplemented for unsupported modes."""
        from src.formats.pdf.images import InpaintingProvider

        provider = InpaintingProvider(mode="none")
        # Should not raise

        provider_lama = InpaintingProvider(mode="lama")
        with pytest.raises(NotImplementedError):
            provider_lama.inpaint(None, None)  # Should raise


# =============================================================================
# QA Report Table/Image Tests
# =============================================================================

class TestQAReportTableImageExtensions:
    """Tests for QA report table and image extensions."""

    def test_qa_report_table_summary(self, temp_dir):
        """QA report should include table summary."""
        from src.qa.report import create_report_manager

        report_path = temp_dir / "qa_report.json"
        qa_manager = create_report_manager(report_path)

        qa_manager.start_processing(
            input_file="test.pdf",
            output_file="output.pdf",
            direction="en2ar",
            mode="bilingual",
            format_type="pdf"
        )

        qa_manager.update_table_summary(
            detected=2,
            translated=2,
            method="docling",
            warnings=["Some tables skipped"]
        )

        qa_manager.finalize()
        qa_manager.save()

        # Load and verify
        with open(report_path) as f:
            report = json.load(f)

        assert "table_summary" in report
        assert report["table_summary"]["detected"] == 2
        assert report["table_summary"]["translated"] == 2
        assert report["table_summary"]["method"] == "docling"
        assert "Some tables skipped" in report["table_summary"]["warnings"]

    def test_qa_report_image_summary(self, temp_dir):
        """QA report should include image summary."""
        from src.qa.report import create_report_manager

        report_path = temp_dir / "qa_report.json"
        qa_manager = create_report_manager(report_path)

        qa_manager.start_processing(
            input_file="test.pdf",
            output_file="output.pdf",
            direction="en2ar",
            mode="bilingual",
            format_type="pdf"
        )

        qa_manager.update_image_summary(
            detected=3,
            captions_added=3,
            resized_count=1,
            warnings=["Image resizing applied"]
        )

        qa_manager.finalize()
        qa_manager.save()

        # Load and verify
        with open(report_path) as f:
            report = json.load(f)

        assert "image_summary" in report
        assert report["image_summary"]["detected"] == 3
        assert report["image_summary"]["captions_added"] == 3
        assert report["image_summary"]["resized_count"] == 1
        assert "Image resizing applied" in report["image_summary"]["warnings"]


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
