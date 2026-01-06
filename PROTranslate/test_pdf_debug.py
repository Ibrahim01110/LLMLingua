"""Debug test script for PDF functionality."""

import sys
from pathlib import Path

# Redirect output to file
log_file = open("test_pdf_debug.log", "w")

def log(msg):
    print(msg)
    log_file.write(msg + "\n")
    log_file.flush()

log("Testing imports...")
try:
    from src.formats.pdf.classifier import classify_pdf, PDFClassifierResult
    log("  ✓ classifier imports OK")
except Exception as e:
    log(f"  ✗ classifier import failed: {e}")

try:
    from src.formats.pdf.parser import parse_pdf, PDFData
    log("  ✓ parser imports OK")
except Exception as e:
    log(f"  ✗ parser import failed: {e}")

try:
    from src.formats.pdf.strategies import PDFStrategy, select_pdf_strategy
    log("  ✓ strategies imports OK")
except Exception as e:
    log(f"  ✗ strategies import failed: {e}")

try:
    from src.formats.pdf.writers.safe_pdf import SafePDFWriter, write_safe_pdf
    log("  ✓ safe_pdf writer imports OK")
except Exception as e:
    log(f"  ✗ safe_pdf writer import failed: {e}")

import fitz

# Test with sample PDF
log("\nTesting with sample PDF...")
sample_pdf = Path("data/input/sample_text.pdf")

if sample_pdf.exists():
    log(f"  Found: {sample_pdf}")
    
    # Test parser
    log("\n  Testing parser...")
    pdf_data = parse_pdf(sample_pdf)
    log(f"    pages: {pdf_data.page_count}")
    log(f"    source_path: {pdf_data.source_path}")
    log(f"    text blocks: {pdf_data.total_text_blocks}")
    
    for i, page in enumerate(pdf_data.pages):
        log(f"    page[{i}] index={page.index}, width={page.width}, height={page.height}, blocks={len(page.blocks)}")
    
    # Test direct PDF creation
    log("\n  Testing direct PDF creation...")
    output_doc = fitz.open()
    
    # Try to copy page from source
    log(f"    Opening source: {pdf_data.source_path}")
    src_doc = fitz.open(pdf_data.source_path)
    log(f"    Source has {len(src_doc)} pages")
    
    # Insert first page
    log("    Inserting page 0...")
    output_doc.insert_pdf(src_doc, from_page=0, to_page=0)
    log(f"    Output now has {len(output_doc)} pages")
    
    # Create a new page
    log("    Creating new page...")
    new_page = output_doc.new_page(width=612, height=792)
    log(f"    Output now has {len(output_doc)} pages")
    
    # Insert text
    log("    Inserting text...")
    new_page.insert_text((50, 50), "Test text", fontsize=12)
    
    # Save
    output_path = Path("outputs/test_pdf_debug.pdf")
    log(f"    Saving to {output_path}...")
    output_doc.save(str(output_path))
    log(f"    Saved successfully!")
    
    src_doc.close()
    output_doc.close()
    
    # Verify
    log("\n  Verifying output...")
    verify_doc = fitz.open(str(output_path))
    log(f"    Output has {len(verify_doc)} pages")
    verify_doc.close()
    
    log("\n✓ Direct PDF test passed!")
    
    # Now test the writer
    log("\n  Testing SafePDFWriter...")
    
    def mock_translate(text):
        return f"[AR] {text}"
    
    writer = SafePDFWriter()
    write_result = writer.write_bilingual(
        pdf_data,
        Path("outputs/test_pdf_bilingual.pdf"),
        mock_translate,
        source_lang="en",
        target_lang="ar"
    )
    
    log(f"    success: {write_result.success}")
    log(f"    pages_written: {write_result.pages_written}")
    log(f"    errors: {write_result.errors}")
    log(f"    warnings: {write_result.warnings}")
    
else:
    log(f"  ✗ Sample PDF not found: {sample_pdf}")

log_file.close()
print("\nLog written to test_pdf_debug.log")
