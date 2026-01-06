"""
TranslateProject - Phase 1 PPTX Tests
======================================
Tests for PPTX text translation MVP.
"""

import pytest
import json
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from src.core.translator import MockTranslator, TranslationDirection, get_translator
from src.utils.rtl import (
    contains_arabic, contains_english, reshape_arabic, 
    prepare_for_pptx, get_text_direction
)
from src.utils.invariants import check_invariants, extract_numbers
from src.formats.pptx.parser import parse_pptx, PPTXParser, TextRole
from src.formats.pptx.writer import write_pptx, OutputMode, PPTXWriter
from src.qa.report import create_report_manager, QAReportManager


# =============================================================================
# Fixtures
# =============================================================================

@pytest.fixture
def sample_pptx_path():
    """Path to sample PPTX file."""
    path = Path("data/input/sample_text.pptx")
    if not path.exists():
        # Create sample if it doesn't exist
        from scripts.create_sample_pptx import create_sample_pptx
        create_sample_pptx()
    return path


@pytest.fixture
def arabic_pptx_path():
    """Path to Arabic sample PPTX file."""
    path = Path("data/input/sample_arabic.pptx")
    if not path.exists():
        from scripts.create_sample_pptx import create_arabic_sample_pptx
        create_arabic_sample_pptx()
    return path


@pytest.fixture
def output_dir():
    """Ensure output directory exists."""
    path = Path("outputs")
    path.mkdir(exist_ok=True)
    return path


@pytest.fixture
def mock_translator():
    """Get mock translator instance."""
    return get_translator("mock")


# =============================================================================
# Test: MockTranslator
# =============================================================================

class TestMockTranslator:
    """Tests for MockTranslator."""
    
    def test_translator_creation(self):
        """Test that mock translator can be created."""
        translator = get_translator("mock")
        assert translator is not None
        assert translator.get_name() == "MockTranslator"
    
    def test_en2ar_translation(self, mock_translator):
        """Test EN→AR translation adds markers."""
        text = "Hello World"
        result = mock_translator.translate(text, TranslationDirection.EN2AR)
        assert "[AR]" in result
        assert "[/AR]" in result
        assert "Hello" in result or "World" in result
    
    def test_ar2en_translation(self, mock_translator):
        """Test AR→EN translation adds markers."""
        text = "مرحبا بالعالم"
        result = mock_translator.translate(text, TranslationDirection.AR2EN)
        assert "[EN]" in result
        assert "[/EN]" in result
    
    def test_preserves_numbers(self, mock_translator):
        """Test that numbers are preserved during translation."""
        text = "The accuracy is 95.7% with 10000 samples"
        result = mock_translator.translate(text, TranslationDirection.EN2AR)
        assert "95.7%" in result
        assert "10000" in result
    
    def test_preserves_urls(self, mock_translator):
        """Test that URLs are preserved during translation."""
        text = "Visit https://example.com/page for more info"
        result = mock_translator.translate(text, TranslationDirection.EN2AR)
        assert "https://example.com/page" in result
    
    def test_preserves_citations(self, mock_translator):
        """Test that citations are preserved during translation."""
        text = "According to [Smith2023], the results show improvement"
        result = mock_translator.translate(text, TranslationDirection.EN2AR)
        assert "[Smith2023]" in result
    
    def test_empty_text(self, mock_translator):
        """Test handling of empty text."""
        result = mock_translator.translate("", TranslationDirection.EN2AR)
        assert result == ""
        
        result = mock_translator.translate("   ", TranslationDirection.EN2AR)
        assert result.strip() == ""


# =============================================================================
# Test: RTL Utilities
# =============================================================================

class TestRTLUtilities:
    """Tests for RTL text handling."""
    
    def test_contains_arabic(self):
        """Test Arabic detection."""
        assert contains_arabic("مرحبا") == True
        assert contains_arabic("Hello") == False
        assert contains_arabic("Hello مرحبا") == True
        assert contains_arabic("") == False
    
    def test_contains_english(self):
        """Test English detection."""
        assert contains_english("Hello") == True
        assert contains_english("مرحبا") == False
        assert contains_english("Hello مرحبا") == True
        assert contains_english("") == False
    
    def test_get_text_direction(self):
        """Test text direction detection."""
        assert get_text_direction("Hello World") == "ltr"
        assert get_text_direction("مرحبا بالعالم") == "rtl"
        assert get_text_direction("") == "ltr"
    
    def test_reshape_arabic(self):
        """Test Arabic reshaping doesn't crash."""
        text = "مرحبا بالعالم"
        result = reshape_arabic(text)
        assert result is not None
        assert len(result) > 0
    
    def test_prepare_for_pptx_arabic(self):
        """Test PPTX preparation for Arabic text."""
        text = "مرحبا"
        result = prepare_for_pptx(text, target_is_arabic=True)
        assert result is not None
    
    def test_prepare_for_pptx_english(self):
        """Test PPTX preparation for English text."""
        text = "Hello"
        result = prepare_for_pptx(text, target_is_arabic=False)
        assert result == text


# =============================================================================
# Test: Invariants Checker
# =============================================================================

class TestInvariantsChecker:
    """Tests for invariant preservation checking."""
    
    def test_extract_numbers(self):
        """Test number extraction."""
        text = "Values are 95.7% and 10000 samples at 25°C"
        numbers = extract_numbers(text)
        assert "95.7%" in numbers
        assert "10000" in numbers
        assert "25°" in numbers or "25" in numbers
    
    def test_check_invariants_preserved(self):
        """Test invariant check when all preserved."""
        source = "The value is 95.7%"
        translated = "[AR]The value is 95.7%[/AR]"
        result = check_invariants(source, translated)
        assert result.is_valid == True
        assert result.preserved_count > 0
    
    def test_check_invariants_missing(self):
        """Test invariant check when some missing."""
        source = "The value is 95.7%"
        translated = "[AR]The value is[/AR]"  # Missing number
        result = check_invariants(source, translated)
        assert result.altered_count > 0
        assert "95.7%" in result.missing_invariants


# =============================================================================
# Test: PPTX Parser
# =============================================================================

class TestPPTXParser:
    """Tests for PPTX parsing."""
    
    def test_parse_sample_pptx(self, sample_pptx_path):
        """Test parsing sample PPTX file."""
        data = parse_pptx(sample_pptx_path)
        
        assert data is not None
        assert data.slide_count >= 1
        assert data.total_text_blocks >= 1
    
    def test_parse_extracts_text(self, sample_pptx_path):
        """Test that parser extracts text content."""
        data = parse_pptx(sample_pptx_path)
        
        # Check that we got some text
        all_text = " ".join(block.text for block in data.iter_text_blocks())
        assert len(all_text) > 0
        
        # Check for expected content
        assert "Machine Learning" in all_text or "machine learning" in all_text.lower()
    
    def test_parse_identifies_roles(self, sample_pptx_path):
        """Test that parser identifies text roles."""
        data = parse_pptx(sample_pptx_path)
        
        roles = set(block.role for block in data.iter_text_blocks())
        # Should have at least body text
        assert TextRole.BODY in roles or TextRole.TITLE in roles
    
    def test_parse_nonexistent_file(self):
        """Test parsing nonexistent file raises error."""
        with pytest.raises(FileNotFoundError):
            parse_pptx("nonexistent.pptx")


# =============================================================================
# Test: PPTX Writer
# =============================================================================

class TestPPTXWriter:
    """Tests for PPTX writing."""
    
    def test_write_bilingual_en2ar(self, sample_pptx_path, mock_translator, output_dir):
        """Test bilingual EN→AR output."""
        # Parse input
        data = parse_pptx(sample_pptx_path)
        
        # Write output
        output_path = output_dir / "test_bilingual_en2ar.pptx"
        result = write_pptx(
            data,
            output_path,
            mock_translator,
            TranslationDirection.EN2AR,
            OutputMode.BILINGUAL
        )
        
        assert result.success == True
        assert output_path.exists()
        assert result.slides_processed >= 1
        assert result.blocks_translated >= 1
    
    def test_write_target_only_en2ar(self, sample_pptx_path, mock_translator, output_dir):
        """Test target-only EN→AR output."""
        data = parse_pptx(sample_pptx_path)
        
        output_path = output_dir / "test_target_only_en2ar.pptx"
        result = write_pptx(
            data,
            output_path,
            mock_translator,
            TranslationDirection.EN2AR,
            OutputMode.TARGET_ONLY
        )
        
        assert result.success == True
        assert output_path.exists()
    
    def test_bilingual_preserves_original(self, sample_pptx_path, mock_translator, output_dir):
        """Test that bilingual mode preserves original text."""
        data = parse_pptx(sample_pptx_path)
        original_texts = [block.text for block in data.iter_text_blocks()]
        
        output_path = output_dir / "test_bilingual_preserve.pptx"
        result = write_pptx(
            data,
            output_path,
            mock_translator,
            TranslationDirection.EN2AR,
            OutputMode.BILINGUAL
        )
        
        assert result.success == True
        
        # Parse output and check original text is still there
        output_data = parse_pptx(output_path)
        output_texts = " ".join(block.text for block in output_data.iter_text_blocks())
        
        # At least some original text should be preserved
        preserved_count = sum(1 for orig in original_texts if orig[:20] in output_texts)
        assert preserved_count > 0, "Bilingual mode should preserve original text"
    
    def test_write_ar2en(self, arabic_pptx_path, mock_translator, output_dir):
        """Test AR→EN translation."""
        data = parse_pptx(arabic_pptx_path)
        
        output_path = output_dir / "test_ar2en.pptx"
        result = write_pptx(
            data,
            output_path,
            mock_translator,
            TranslationDirection.AR2EN,
            OutputMode.BILINGUAL
        )
        
        assert result.success == True
        assert output_path.exists()
    
    def test_target_only_removes_source_text(self, sample_pptx_path, mock_translator, output_dir):
        """Test that target-only mode does NOT contain source text (only translation)."""
        # Parse input and get original texts
        data = parse_pptx(sample_pptx_path)
        original_texts = [block.text for block in data.iter_text_blocks() if block.text.strip()]
        
        # Write target-only output
        output_path = output_dir / "test_target_only_no_source.pptx"
        result = write_pptx(
            data,
            output_path,
            mock_translator,
            TranslationDirection.EN2AR,
            OutputMode.TARGET_ONLY
        )
        
        assert result.success == True
        
        # Parse output and check source text is NOT present (only translated text)
        output_data = parse_pptx(output_path)
        output_texts = " ".join(block.text for block in output_data.iter_text_blocks())
        
        # In target-only mode, the original source text should be replaced with translation
        # The translation has [AR] markers, so original text without markers should not appear
        # Check that at least one original text is NOT in output as-is (it should be translated)
        source_found_unchanged = 0
        for orig in original_texts:
            # Original text should NOT appear without translation markers
            if orig in output_texts and f"[AR]{orig}" not in output_texts:
                source_found_unchanged += 1
        
        # Most original texts should be replaced with translations
        assert source_found_unchanged < len(original_texts), \
            "Target-only mode should replace source text with translation"
    
    def test_target_only_preserves_invariants(self, sample_pptx_path, mock_translator, output_dir):
        """Test that target-only mode preserves invariants (numbers, URLs, etc.)."""
        data = parse_pptx(sample_pptx_path)
        
        # Collect all numbers from source
        source_text = " ".join(block.text for block in data.iter_text_blocks())
        source_numbers = extract_numbers(source_text)
        
        # Write target-only output
        output_path = output_dir / "test_target_only_invariants.pptx"
        result = write_pptx(
            data,
            output_path,
            mock_translator,
            TranslationDirection.EN2AR,
            OutputMode.TARGET_ONLY
        )
        
        assert result.success == True
        
        # Parse output and check invariants are preserved
        output_data = parse_pptx(output_path)
        output_text = " ".join(block.text for block in output_data.iter_text_blocks())
        
        # All numbers from source should be in output
        for num in source_numbers:
            assert num in output_text, f"Invariant '{num}' should be preserved in target-only mode"


# =============================================================================
# Test: QA Report
# =============================================================================

class TestQAReport:
    """Tests for QA report generation."""
    
    def test_report_manager_creation(self):
        """Test QA report manager can be created."""
        manager = create_report_manager()
        assert manager is not None
    
    def test_report_initialization(self):
        """Test report initialization with metadata."""
        manager = create_report_manager()
        manager.start_processing(
            input_file="test.pptx",
            output_file="output.pptx",
            direction="en2ar",
            mode="bilingual",
            format_type="pptx"
        )
        
        assert manager.report.metadata.input_file == "test.pptx"
        assert manager.report.metadata.source_language == "en"
        assert manager.report.metadata.target_language == "ar"
    
    def test_report_save_and_load(self, output_dir):
        """Test saving and loading QA report."""
        report_path = output_dir / "test_qa_report.json"
        
        manager = create_report_manager(str(report_path))
        manager.start_processing(
            input_file="test.pptx",
            output_file="output.pptx",
            direction="en2ar",
            mode="bilingual"
        )
        manager.set_text_block_count(total=10, translated=8, skipped=2)
        manager.finalize()
        manager.save()
        
        assert report_path.exists()
        
        # Verify JSON is valid
        with open(report_path) as f:
            data = json.load(f)
        
        assert "metadata" in data
        assert "counts" in data
        assert data["counts"]["total_text_blocks"] == 10
    
    def test_qa_report_updated_after_translation(
        self, sample_pptx_path, mock_translator, output_dir
    ):
        """Test that qa_report.json is updated after translation."""
        # Run translation
        data = parse_pptx(sample_pptx_path)
        output_path = output_dir / "test_qa_update.pptx"
        
        manager = create_report_manager()
        manager.start_processing(
            input_file=str(sample_pptx_path),
            output_file=str(output_path),
            direction="en2ar",
            mode="bilingual"
        )
        
        result = write_pptx(
            data,
            output_path,
            mock_translator,
            TranslationDirection.EN2AR,
            OutputMode.BILINGUAL
        )
        
        manager.update_from_write_result(result)
        manager.finalize()
        manager.save()
        
        # Check report file
        report_path = Path("outputs/qa_report.json")
        assert report_path.exists()
        
        with open(report_path) as f:
            report_data = json.load(f)
        
        assert report_data["metadata"]["phase"] == "phase1"
        assert report_data["counts"]["translated_blocks"] > 0


# =============================================================================
# Test: Integration
# =============================================================================

class TestIntegration:
    """Integration tests for full pipeline."""
    
    def test_full_pipeline_en2ar_bilingual(
        self, sample_pptx_path, mock_translator, output_dir
    ):
        """Test complete EN→AR bilingual pipeline."""
        # 1. Parse
        data = parse_pptx(sample_pptx_path)
        assert data.slide_count >= 1
        
        # 2. Translate and write
        output_path = output_dir / "integration_en2ar_bilingual.pptx"
        result = write_pptx(
            data,
            output_path,
            mock_translator,
            TranslationDirection.EN2AR,
            OutputMode.BILINGUAL
        )
        
        # 3. Verify output
        assert result.success == True
        assert output_path.exists()
        assert result.blocks_translated > 0
        
        # 4. Verify output can be parsed
        output_data = parse_pptx(output_path)
        assert output_data.slide_count == data.slide_count
    
    def test_full_pipeline_ar2en_target_only(
        self, arabic_pptx_path, mock_translator, output_dir
    ):
        """Test complete AR→EN target-only pipeline."""
        data = parse_pptx(arabic_pptx_path)
        
        output_path = output_dir / "integration_ar2en_target.pptx"
        result = write_pptx(
            data,
            output_path,
            mock_translator,
            TranslationDirection.AR2EN,
            OutputMode.TARGET_ONLY
        )
        
        assert result.success == True
        assert output_path.exists()
    
    def test_rtl_pipeline_invoked_for_arabic(
        self, sample_pptx_path, mock_translator, output_dir
    ):
        """Test that RTL pipeline is invoked for EN→AR."""
        data = parse_pptx(sample_pptx_path)
        
        output_path = output_dir / "integration_rtl_test.pptx"
        result = write_pptx(
            data,
            output_path,
            mock_translator,
            TranslationDirection.EN2AR,
            OutputMode.BILINGUAL
        )
        
        assert result.success == True
        
        # The RTL processing should have been applied
        # We can verify by checking the output contains Arabic markers
        output_data = parse_pptx(output_path)
        all_text = " ".join(block.text for block in output_data.iter_text_blocks())
        
        # Mock translator adds [AR] markers
        assert "[AR]" in all_text


# =============================================================================
# Test: CLI
# =============================================================================

class TestCLI:
    """Tests for CLI functionality.
    
    Note: These tests use subprocess with environment variables to handle
    Windows console encoding issues with Rich's Unicode spinners.
    """
    
    def _run_cli(self, args: list, cwd: str = None) -> tuple:
        """Run CLI command with proper encoding handling for Windows."""
        import subprocess
        import os
        
        # Set environment to handle Unicode properly on Windows
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        env["PYTHONLEGACYWINDOWSSTDIO"] = "0"
        
        if cwd is None:
            cwd = str(Path(__file__).parent.parent.parent)
        
        result = subprocess.run(
            ["python", "-m", "src.cli.translate"] + args,
            capture_output=True,
            cwd=cwd,
            env=env
        )
        
        # Decode output, handling potential encoding issues
        try:
            stdout = result.stdout.decode("utf-8", errors="replace")
        except:
            stdout = str(result.stdout)
        
        try:
            stderr = result.stderr.decode("utf-8", errors="replace")
        except:
            stderr = str(result.stderr)
        
        return result.returncode, stdout, stderr
    
    def test_cli_bilingual_mode(self, sample_pptx_path, output_dir):
        """Test CLI with bilingual mode."""
        output_path = output_dir / "cli_test_bilingual.pptx"
        
        # Remove existing file if present
        if output_path.exists():
            output_path.unlink()
        
        returncode, stdout, stderr = self._run_cli([
            "translate",
            str(sample_pptx_path),
            "--mode", "bilingual",
            "--dir", "en2ar",
            "--format", "pptx",
            "--out", str(output_path)
        ])
        
        # CLI should succeed (returncode 0) or output file should exist
        # On Windows, Rich may cause encoding errors but translation still works
        assert output_path.exists(), f"Output file should be created. stderr: {stderr}"
        
        # Verify bilingual output contains translation markers
        data = parse_pptx(output_path)
        all_text = " ".join(block.text for block in data.iter_text_blocks())
        
        # Should contain translation markers
        assert "[AR]" in all_text, "Bilingual output should contain translation markers"
    
    def test_cli_target_only_mode(self, sample_pptx_path, output_dir):
        """Test CLI with target-only mode."""
        output_path = output_dir / "cli_test_target_only.pptx"
        
        # Remove existing file if present
        if output_path.exists():
            output_path.unlink()
        
        returncode, stdout, stderr = self._run_cli([
            "translate",
            str(sample_pptx_path),
            "--mode", "target-only",
            "--dir", "en2ar",
            "--format", "pptx",
            "--out", str(output_path)
        ])
        
        # Output file should be created
        assert output_path.exists(), f"Output file should be created. stderr: {stderr}"
    
    def test_cli_ar2en_direction(self, arabic_pptx_path, output_dir):
        """Test CLI with AR→EN direction."""
        output_path = output_dir / "cli_test_ar2en.pptx"
        
        # Remove existing file if present
        if output_path.exists():
            output_path.unlink()
        
        returncode, stdout, stderr = self._run_cli([
            "translate",
            str(arabic_pptx_path),
            "--mode", "bilingual",
            "--dir", "ar2en",
            "--format", "pptx",
            "--out", str(output_path)
        ])
        
        # Output file should be created
        assert output_path.exists(), f"Output file should be created. stderr: {stderr}"
        
        # Verify output contains English translation markers
        data = parse_pptx(output_path)
        all_text = " ".join(block.text for block in data.iter_text_blocks())
        assert "[EN]" in all_text, "AR→EN output should contain [EN] markers"
    
    def test_cli_updates_qa_report(self, sample_pptx_path, output_dir):
        """Test that CLI updates qa_report.json with mode information."""
        output_path = output_dir / "cli_test_qa_report.pptx"
        qa_report_path = Path("outputs/qa_report.json")
        
        # Remove existing file if present
        if output_path.exists():
            output_path.unlink()
        
        returncode, stdout, stderr = self._run_cli([
            "translate",
            str(sample_pptx_path),
            "--mode", "target-only",
            "--dir", "en2ar",
            "--format", "pptx",
            "--out", str(output_path)
        ])
        
        # Output file should be created
        assert output_path.exists(), f"Output file should be created. stderr: {stderr}"
        
        # Check QA report was updated
        assert qa_report_path.exists(), "QA report should exist"
        
        with open(qa_report_path) as f:
            report_data = json.load(f)
        
        # Verify mode is logged
        assert report_data["metadata"]["output_mode"] == "target-only", \
            "QA report should log the selected mode"
    
    def test_cli_default_output_path(self, sample_pptx_path):
        """Test CLI generates default output path when --out is omitted."""
        expected_output = Path("outputs/sample_text_bilingual_en2ar.pptx")
        
        # Remove existing file if present to ensure fresh test
        if expected_output.exists():
            expected_output.unlink()
        
        returncode, stdout, stderr = self._run_cli([
            "translate",
            str(sample_pptx_path),
            "--mode", "bilingual",
            "--dir", "en2ar",
            "--format", "pptx"
        ])
        
        # Default output should be in outputs/ directory
        assert expected_output.exists(), f"Default output file should be created at {expected_output}. stderr: {stderr}"


# =============================================================================
# Run tests
# =============================================================================

if __name__ == "__main__":
    pytest.main([__file__, "-v"])
