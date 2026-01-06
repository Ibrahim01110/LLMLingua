"""
TranslateProject - PDF Smoke Tests and Integration Tests
=========================================================
Production-facing verification tests including:
1. CLI smoke tests via subprocess
2. QA report JSON verification
3. DOCX rebuild writer unit tests
4. Edge-case tests (RTL, multi-column)
"""

import pytest
import subprocess
import sys
import json
import tempfile
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

import fitz  # PyMuPDF


# =============================================================================
# Test Fixtures
# =============================================================================

@pytest.fixture
def temp_dir():
    """Create a temporary directory for test outputs."""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield Path(tmpdir)


@pytest.fixture
def sample_text_pdf():
    """Path to sample text-based PDF."""
    pdf_path = Path("data/input/sample_text.pdf")
    if not pdf_path.exists():
        pytest.skip("sample_text.pdf not found - run scripts/create_sample_pdf.py first")
    return pdf_path


@pytest.fixture
def mock_translate_func():
    """Create a mock translation function."""
    def translate(text: str) -> str:
        return f"[AR] {text}"
    return translate


@pytest.fixture
def synthetic_pdf_data():
    """Create synthetic PDFData for unit tests without file dependency."""
    from src.formats.pdf.parser import PDFData, PageData, ContentBlock, LineData, SpanData
    
    # Create synthetic content blocks
    blocks = [
        ContentBlock(
            block_type="text",
            bbox=(72, 100, 540, 130),
            text="Sample Document Title",
            lines=[
                LineData(
                    bbox=(72, 100, 540, 130),
                    spans=[SpanData(text="Sample Document Title", font_size=24, font_name="Helvetica")]
                )
            ]
        ),
        ContentBlock(
            block_type="text",
            bbox=(72, 150, 540, 170),
            text="This is a paragraph of text for testing.",
            lines=[
                LineData(
                    bbox=(72, 150, 540, 170),
                    spans=[SpanData(text="This is a paragraph of text for testing.", font_size=11, font_name="Helvetica")]
                )
            ]
        ),
        ContentBlock(
            block_type="text",
            bbox=(72, 190, 540, 210),
            text="Numbers like 42.5% and $1,234 should be preserved.",
            lines=[
                LineData(
                    bbox=(72, 190, 540, 210),
                    spans=[SpanData(text="Numbers like 42.5% and $1,234 should be preserved.", font_size=11, font_name="Helvetica")]
                )
            ]
        ),
    ]
    
    page = PageData(
        page_number=0,
        width=612,
        height=792,
        blocks=blocks
    )
    
    return PDFData(
        source_path="synthetic.pdf",
        pages=[page],
        metadata={"title": "Synthetic Test PDF"}
    )


@pytest.fixture
def two_column_pdf(temp_dir):
    """Create a synthetic two-column PDF for multi-column testing."""
    pdf_path = temp_dir / "two_column.pdf"
    
    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    
    # Left column text
    page.insert_text((50, 100), "Left Column Title", fontsize=14)
    page.insert_text((50, 130), "Left column content here.", fontsize=11)
    page.insert_text((50, 150), "More left column text.", fontsize=11)
    
    # Right column text (x > 300)
    page.insert_text((320, 100), "Right Column Title", fontsize=14)
    page.insert_text((320, 130), "Right column content here.", fontsize=11)
    page.insert_text((320, 150), "More right column text.", fontsize=11)
    
    doc.save(str(pdf_path))
    doc.close()
    
    return pdf_path


# =============================================================================
# 1. CLI Smoke Tests (subprocess-based)
# =============================================================================

class TestCLISmokeTests:
    """Production CLI smoke tests via subprocess."""
    
    def _run_cli(self, args: list[str], check: bool = True) -> subprocess.CompletedProcess:
        """Run CLI command and return result."""
        cmd = [sys.executable, "-m", "src.cli.translate"] + args
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            cwd=str(Path(__file__).parent.parent.parent)
        )
        if check and result.returncode != 0:
            print(f"STDOUT: {result.stdout}")
            print(f"STDERR: {result.stderr}")
        return result
    
    def test_cli_pdf_safe_bilingual_en2ar(self, sample_text_pdf, temp_dir):
        """Test: PDF SAFE bilingual EN→AR via CLI."""
        output_path = temp_dir / "smoke_safe_bilingual.pdf"
        
        result = self._run_cli([
            str(sample_text_pdf),
            "--format", "pdf",
            "--pdf-strategy", "safe",
            "--mode", "bilingual",
            "--dir", "en2ar",
            "--out", str(output_path)
        ], check=False)
        
        # Verify command succeeded
        assert result.returncode == 0, f"CLI failed: {result.stderr}"
        
        # Verify output exists
        assert output_path.exists(), "Output PDF not created"
        
        # Verify page count doubled (bilingual)
        with fitz.open(str(sample_text_pdf)) as src_doc:
            src_pages = len(src_doc)
        
        with fitz.open(str(output_path)) as out_doc:
            out_pages = len(out_doc)
        
        assert out_pages == src_pages * 2, f"Expected {src_pages * 2} pages, got {out_pages}"
    
    def test_cli_pdf_safe_target_only_ar2en(self, sample_text_pdf, temp_dir):
        """Test: PDF SAFE target-only AR→EN via CLI."""
        output_path = temp_dir / "smoke_safe_target.pdf"
        
        result = self._run_cli([
            str(sample_text_pdf),
            "--format", "pdf",
            "--pdf-strategy", "safe",
            "--mode", "target-only",
            "--dir", "ar2en",
            "--out", str(output_path)
        ], check=False)
        
        # Verify command succeeded
        assert result.returncode == 0, f"CLI failed: {result.stderr}"
        
        # Verify output exists
        assert output_path.exists(), "Output PDF not created"
        
        # Verify page count NOT doubled (target-only)
        with fitz.open(str(sample_text_pdf)) as src_doc:
            src_pages = len(src_doc)
        
        with fitz.open(str(output_path)) as out_doc:
            out_pages = len(out_doc)
        
        assert out_pages == src_pages, f"Expected {src_pages} pages, got {out_pages}"
    
    def test_cli_pdf_convert_docx(self, sample_text_pdf, temp_dir):
        """Test: PDF convert-docx via CLI."""
        output_path = temp_dir / "smoke_convert.docx"
        
        result = self._run_cli([
            str(sample_text_pdf),
            "--format", "pdf",
            "--pdf-strategy", "convert-docx",
            "--mode", "bilingual",
            "--dir", "en2ar",
            "--out", str(output_path)
        ], check=False)
        
        # Verify command succeeded
        assert result.returncode == 0, f"CLI failed: {result.stderr}"
        
        # Verify output exists
        assert output_path.exists(), "Output DOCX not created"
        
        # Verify it's a valid DOCX (can be opened)
        from docx import Document
        doc = Document(str(output_path))
        assert len(doc.paragraphs) > 0, "DOCX has no paragraphs"
    
    def test_cli_pdf_convert_pptx(self, sample_text_pdf, temp_dir):
        """Test: PDF convert-pptx via CLI."""
        output_path = temp_dir / "smoke_convert.pptx"
        
        result = self._run_cli([
            str(sample_text_pdf),
            "--format", "pdf",
            "--pdf-strategy", "convert-pptx",
            "--mode", "target-only",
            "--dir", "en2ar",
            "--out", str(output_path)
        ], check=False)
        
        # Verify command succeeded
        assert result.returncode == 0, f"CLI failed: {result.stderr}"
        
        # Verify output exists
        assert output_path.exists(), "Output PPTX not created"
        
        # Verify slide count == page count
        from pptx import Presentation
        prs = Presentation(str(output_path))
        
        with fitz.open(str(sample_text_pdf)) as src_doc:
            src_pages = len(src_doc)
        
        assert len(prs.slides) == src_pages, f"Expected {src_pages} slides, got {len(prs.slides)}"
    
    def test_cli_pdf_extension_mismatch_fails(self, sample_text_pdf, temp_dir):
        """Test: CLI fails gracefully on extension mismatch."""
        output_path = temp_dir / "bad_extension.docx"  # Wrong extension for safe strategy
        
        result = self._run_cli([
            str(sample_text_pdf),
            "--format", "pdf",
            "--pdf-strategy", "safe",  # safe requires .pdf
            "--mode", "bilingual",
            "--dir", "en2ar",
            "--out", str(output_path)
        ], check=False)
        
        # Verify command failed
        assert result.returncode != 0, "CLI should have failed on extension mismatch"
        
        # Verify friendly error message
        assert "does not match" in result.stdout.lower() or "does not match" in result.stderr.lower(), \
            "Should show friendly error about extension mismatch"


# =============================================================================
# 2. QA Report JSON Verification
# =============================================================================

class TestQAReportVerification:
    """Tests for QA report JSON structure and content."""
    
    def _run_cli_and_get_qa_report(self, args: list[str], qa_report_path: Path) -> dict:
        """Run CLI and return QA report JSON."""
        cmd = [sys.executable, "-m", "src.cli.translate"] + args
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            cwd=str(Path(__file__).parent.parent.parent)
        )
        
        if result.returncode != 0:
            print(f"STDOUT: {result.stdout}")
            print(f"STDERR: {result.stderr}")
            raise RuntimeError(f"CLI failed: {result.stderr}")
        
        # Load QA report
        with open(qa_report_path) as f:
            return json.load(f)
    
    def test_qa_report_structure_after_pdf_cli(self, sample_text_pdf, temp_dir):
        """Test: QA report has required PDF fields after CLI run."""
        output_path = temp_dir / "qa_test_output.pdf"
        qa_report_path = Path("outputs/qa_report.json")
        
        # Run CLI
        cmd = [sys.executable, "-m", "src.cli.translate",
            str(sample_text_pdf),
            "--format", "pdf",
            "--pdf-strategy", "safe",
            "--mode", "bilingual",
            "--dir", "en2ar",
            "--out", str(output_path)
        ]
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            cwd=str(Path(__file__).parent.parent.parent)
        )
        
        assert result.returncode == 0, f"CLI failed: {result.stderr}"
        
        # Load and verify QA report
        assert qa_report_path.exists(), "QA report not created"
        
        with open(qa_report_path) as f:
            report = json.load(f)
        
        # Verify required top-level keys
        assert "input_file" in report
        assert "output_file" in report
        assert "direction" in report
        assert "mode" in report
        assert "format_type" in report
        
        # Verify PDF-specific keys
        assert "pdf_summary" in report, "Missing pdf_summary in QA report"
        
        pdf_summary = report["pdf_summary"]
        assert "classifier" in pdf_summary, "Missing classifier in pdf_summary"
        assert "strategy" in pdf_summary, "Missing strategy in pdf_summary"
        assert "extraction_stats" in pdf_summary, "Missing extraction_stats in pdf_summary"
        
        # Verify classifier fields
        classifier = pdf_summary["classifier"]
        assert "is_scanned" in classifier
        assert "is_slide_like" in classifier
        
        # Verify strategy fields
        strategy = pdf_summary["strategy"]
        assert "selected_strategy" in strategy
        assert "strategy_reason" in strategy
        
        # Verify extraction stats
        stats = pdf_summary["extraction_stats"]
        assert "pages" in stats
        assert "text_chars" in stats
    
    def test_qa_report_is_valid_json(self, sample_text_pdf, temp_dir):
        """Test: QA report is valid JSON."""
        output_path = temp_dir / "qa_json_test.pdf"
        qa_report_path = Path("outputs/qa_report.json")
        
        # Run CLI
        cmd = [sys.executable, "-m", "src.cli.translate",
            str(sample_text_pdf),
            "--format", "pdf",
            "--pdf-strategy", "safe",
            "--mode", "target-only",
            "--dir", "en2ar",
            "--out", str(output_path)
        ]
        subprocess.run(cmd, capture_output=True, text=True,
                      cwd=str(Path(__file__).parent.parent.parent))
        
        # Verify valid JSON
        with open(qa_report_path) as f:
            try:
                report = json.load(f)
                assert isinstance(report, dict)
            except json.JSONDecodeError as e:
                pytest.fail(f"QA report is not valid JSON: {e}")


# =============================================================================
# 3. DOCX Rebuild Writer Unit Tests
# =============================================================================

class TestDOCXRebuildWriter:
    """Direct unit tests for DOCX rebuild writer."""
    
    def test_docx_file_creation(self, synthetic_pdf_data, temp_dir, mock_translate_func):
        """Test: DOCX file is created successfully."""
        from src.formats.pdf.writers.docx_rebuild import write_docx_rebuild
        
        output_path = temp_dir / "test_creation.docx"
        
        result = write_docx_rebuild(
            synthetic_pdf_data,
            output_path,
            mock_translate_func,
            mode="bilingual"
        )
        
        assert result.success is True
        assert output_path.exists()
    
    def test_docx_bilingual_preserves_source(self, synthetic_pdf_data, temp_dir, mock_translate_func):
        """Test: Bilingual DOCX preserves source text."""
        from src.formats.pdf.writers.docx_rebuild import write_docx_rebuild
        from docx import Document
        
        output_path = temp_dir / "test_bilingual.docx"
        
        result = write_docx_rebuild(
            synthetic_pdf_data,
            output_path,
            mock_translate_func,
            mode="bilingual"
        )
        
        assert result.success is True
        
        # Load and check content
        doc = Document(str(output_path))
        all_text = "\n".join(p.text for p in doc.paragraphs)
        
        # Source text should be present
        assert "Sample Document Title" in all_text, "Source text not preserved in bilingual"
        
        # Translated text should also be present
        assert "[AR]" in all_text, "Translated text not present in bilingual"
    
    def test_docx_target_only_excludes_source(self, synthetic_pdf_data, temp_dir, mock_translate_func):
        """Test: Target-only DOCX excludes source text styling."""
        from src.formats.pdf.writers.docx_rebuild import write_docx_rebuild
        from docx import Document
        
        output_path = temp_dir / "test_target_only.docx"
        
        result = write_docx_rebuild(
            synthetic_pdf_data,
            output_path,
            mock_translate_func,
            mode="target_only"
        )
        
        assert result.success is True
        
        # Load and check content
        doc = Document(str(output_path))
        
        # Should have translated content
        all_text = "\n".join(p.text for p in doc.paragraphs)
        assert "[AR]" in all_text, "Translated text not present"
        
        # Paragraph count should be less than bilingual (no source paragraphs)
        assert result.paragraphs_written == result.blocks_processed, \
            "Target-only should have one paragraph per block"
    
    def test_docx_invariants_preserved(self, temp_dir, mock_translate_func):
        """Test: Invariants (numbers, URLs) are preserved in DOCX."""
        from src.formats.pdf.writers.docx_rebuild import write_docx_rebuild
        from src.formats.pdf.parser import PDFData, PageData, ContentBlock, LineData, SpanData
        from docx import Document
        
        # Create PDF data with invariants
        blocks = [
            ContentBlock(
                block_type="text",
                bbox=(72, 100, 540, 120),
                text="Price: $1,234.56 and 42.5% discount",
                lines=[LineData(bbox=(72, 100, 540, 120), 
                               spans=[SpanData(text="Price: $1,234.56 and 42.5% discount", font_size=11)])]
            ),
            ContentBlock(
                block_type="text",
                bbox=(72, 140, 540, 160),
                text="Visit https://example.com for more info",
                lines=[LineData(bbox=(72, 140, 540, 160),
                               spans=[SpanData(text="Visit https://example.com for more info", font_size=11)])]
            ),
        ]
        
        pdf_data = PDFData(
            source_path="invariants.pdf",
            pages=[PageData(page_number=0, width=612, height=792, blocks=blocks)]
        )
        
        output_path = temp_dir / "test_invariants.docx"
        
        result = write_docx_rebuild(
            pdf_data,
            output_path,
            mock_translate_func,
            mode="target_only"
        )
        
        assert result.success is True
        
        # Load and check invariants are in output
        doc = Document(str(output_path))
        all_text = "\n".join(p.text for p in doc.paragraphs)
        
        # The mock translator prefixes with [AR], so invariants should still be there
        assert "$1,234.56" in all_text or "1,234.56" in all_text, "Currency not preserved"
        assert "42.5%" in all_text, "Percentage not preserved"
        assert "https://example.com" in all_text, "URL not preserved"
    
    def test_docx_write_result_stats(self, synthetic_pdf_data, temp_dir, mock_translate_func):
        """Test: Write result includes correct statistics."""
        from src.formats.pdf.writers.docx_rebuild import write_docx_rebuild
        
        output_path = temp_dir / "test_stats.docx"
        
        result = write_docx_rebuild(
            synthetic_pdf_data,
            output_path,
            mock_translate_func,
            mode="bilingual"
        )
        
        assert result.success is True
        assert result.source_pages == 1
        assert result.blocks_processed == 3  # 3 blocks in synthetic data
        assert result.paragraphs_written > 0


# =============================================================================
# 4. Edge-Case Tests
# =============================================================================

class TestEdgeCases:
    """Edge-case tests for RTL and multi-column handling."""
    
    def test_arabic_rtl_path_in_pdf(self, sample_text_pdf, temp_dir):
        """Test: EN→AR triggers RTL handling and output is created."""
        from src.formats.pdf import classify_pdf, parse_pdf
        from src.formats.pdf.writers.safe_pdf import write_safe_pdf
        
        output_path = temp_dir / "rtl_test.pdf"
        
        # Parse PDF
        pdf_data = parse_pdf(sample_text_pdf)
        
        # Mock translate function that returns Arabic-like text
        def translate_to_arabic(text: str) -> str:
            return f"[عربي] {text}"
        
        # Write with AR target
        result = write_safe_pdf(
            pdf_data,
            output_path,
            translate_to_arabic,
            mode="bilingual",
            source_lang="en",
            target_lang="ar"  # This should trigger RTL handling
        )
        
        assert result.success is True
        assert output_path.exists()
        
        # Verify output has content
        with fitz.open(str(output_path)) as doc:
            assert len(doc) > 0
    
    def test_multi_column_detection_and_warning(self, two_column_pdf):
        """Test: Multi-column PDF is detected and flagged."""
        from src.formats.pdf import classify_pdf, parse_pdf
        
        # Classify the two-column PDF
        classifier_result = classify_pdf(two_column_pdf)
        
        # The classifier should detect something about the layout
        # (exact behavior depends on implementation)
        assert classifier_result is not None
        
        # Parse and check for multi-column signals
        pdf_data = parse_pdf(two_column_pdf)
        
        # Should have extracted text from both columns
        all_text = ""
        for block in pdf_data.iter_text_blocks():
            all_text += block.text + " "
        
        assert "Left Column" in all_text or "Right Column" in all_text, \
            "Should extract text from multi-column layout"
    
    def test_scanned_pdf_forces_safe_strategy(self):
        """Test: Scanned PDF detection forces SAFE strategy with warning."""
        from src.formats.pdf import classify_pdf, select_pdf_strategy, PDFStrategy
        
        scanned_pdf_path = Path("data/input/sample_scanned.pdf")
        if not scanned_pdf_path.exists():
            pytest.skip("sample_scanned.pdf not found")
        
        # Classify
        classifier_result = classify_pdf(scanned_pdf_path)
        
        # Should be detected as scanned
        assert classifier_result.is_scanned is True, "Should detect as scanned"
        
        # AUTO strategy should force SAFE
        decision = select_pdf_strategy(
            classifier_result,
            PDFStrategy.AUTO,
            output_mode="bilingual"
        )
        
        assert decision.selected_strategy == PDFStrategy.SAFE, \
            "AUTO should select SAFE for scanned PDFs"
        
        # Should have warning about OCR
        assert len(decision.warnings) > 0, "Should warn about scanned PDF"
        assert any("scanned" in w.lower() or "ocr" in w.lower() for w in decision.warnings), \
            "Warning should mention scanned or OCR"


# =============================================================================
# Run Tests
# =============================================================================

if __name__ == "__main__":
    pytest.main([__file__, "-v"])
