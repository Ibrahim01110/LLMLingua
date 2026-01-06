"""Quick test script for PDF functionality."""

import sys
from pathlib import Path

# Test imports
print("Testing imports...")
try:
    from src.formats.pdf.classifier import classify_pdf, PDFClassifierResult
    print("  ✓ classifier imports OK")
except Exception as e:
    print(f"  ✗ classifier import failed: {e}")

try:
    from src.formats.pdf.parser import parse_pdf, PDFData
    print("  ✓ parser imports OK")
except Exception as e:
    print(f"  ✗ parser import failed: {e}")

try:
    from src.formats.pdf.strategies import PDFStrategy, select_pdf_strategy
    print("  ✓ strategies imports OK")
except Exception as e:
    print(f"  ✗ strategies import failed: {e}")

try:
    from src.formats.pdf.writers.safe_pdf import write_safe_pdf
    print("  ✓ safe_pdf writer imports OK")
except Exception as e:
    print(f"  ✗ safe_pdf writer import failed: {e}")

try:
    from src.formats.pdf.writers.pptx_convert import write_pptx_convert
    print("  ✓ pptx_convert writer imports OK")
except Exception as e:
    print(f"  ✗ pptx_convert writer import failed: {e}")

try:
    from src.formats.pdf.writers.docx_rebuild import write_docx_rebuild
    print("  ✓ docx_rebuild writer imports OK")
except Exception as e:
    print(f"  ✗ docx_rebuild writer import failed: {e}")

# Test with sample PDF
print("\nTesting with sample PDF...")
sample_pdf = Path("data/input/sample_text.pdf")

if sample_pdf.exists():
    print(f"  Found: {sample_pdf}")
    
    # Test classifier
    print("\n  Testing classifier...")
    result = classify_pdf(sample_pdf)
    print(f"    is_scanned: {result.is_scanned}")
    print(f"    is_slide_like: {result.is_slide_like}")
    print(f"    pages: {result.signals.total_pages}")
    print(f"    chars/page: {result.signals.avg_chars_per_page:.0f}")
    
    # Test parser
    print("\n  Testing parser...")
    pdf_data = parse_pdf(sample_pdf)
    print(f"    pages: {pdf_data.page_count}")
    print(f"    text blocks: {pdf_data.total_text_blocks}")
    print(f"    text chars: {pdf_data.total_text_chars}")
    
    # Test strategy selection
    print("\n  Testing strategy selection...")
    decision = select_pdf_strategy(
        result,
        PDFStrategy.AUTO,
        output_mode="bilingual"
    )
    print(f"    selected: {decision.selected_strategy.value}")
    print(f"    reason: {decision.reason}")
    
    # Test safe PDF writer
    print("\n  Testing safe PDF writer (bilingual)...")
    output_path = Path("outputs/test_pdf_bilingual.pdf")
    
    # Debug: Check pdf_data
    print(f"    DEBUG: pdf_data.page_count = {pdf_data.page_count}")
    print(f"    DEBUG: pdf_data.source_path = {pdf_data.source_path}")
    print(f"    DEBUG: pdf_data.pages = {len(pdf_data.pages)}")
    for i, page in enumerate(pdf_data.pages):
        print(f"    DEBUG: page[{i}] index={page.index}, width={page.width}, height={page.height}, blocks={len(page.blocks)}")
    
    def mock_translate(text):
        return f"[AR] {text}"
    
    try:
        write_result = write_safe_pdf(
            pdf_data,
            output_path,
            mock_translate,
            mode="bilingual",
            source_lang="en",
            target_lang="ar"
        )
        
        print(f"    success: {write_result.success}")
        print(f"    pages written: {write_result.pages_written}")
        print(f"    output: {output_path}")
        
        if write_result.errors:
            print(f"    errors: {write_result.errors}")
        
        if write_result.success:
            import fitz
            with fitz.open(str(output_path)) as doc:
                print(f"    verified page count: {len(doc)} (expected: {pdf_data.page_count * 2})")
    except Exception as e:
        print(f"    ✗ Writer failed with exception: {e}")
        import traceback
        traceback.print_exc()
    
    print("\n✓ All tests completed!")
else:
    print(f"  ✗ Sample PDF not found: {sample_pdf}")
    print("  Run: python scripts/create_sample_pdf.py")
