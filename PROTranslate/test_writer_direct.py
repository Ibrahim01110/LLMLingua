"""Direct test of SafePDFWriter."""
import fitz
from pathlib import Path
from src.formats.pdf.parser import parse_pdf
from src.formats.pdf.writers.safe_pdf import SafePDFWriter

# Parse sample PDF
sample_pdf = Path("data/input/sample_text.pdf")
print(f"Parsing: {sample_pdf}")
pdf_data = parse_pdf(sample_pdf)
print(f"  Pages: {pdf_data.page_count}")
print(f"  Source path: {pdf_data.source_path}")

# Check if source exists
print(f"  Source exists: {Path(pdf_data.source_path).exists()}")

# Test manual page copy
print("\nTesting manual page copy...")
output_doc = fitz.open()
src_doc = fitz.open(pdf_data.source_path)
print(f"  Source doc pages: {len(src_doc)}")

# Copy first page
output_doc.insert_pdf(src_doc, from_page=0, to_page=0)
print(f"  After insert: {len(output_doc)} pages")

# Add new page
new_page = output_doc.new_page(width=pdf_data.pages[0].width, height=pdf_data.pages[0].height)
print(f"  After new_page: {len(output_doc)} pages")

# Save
output_path = Path("outputs/test_manual_copy.pdf")
output_doc.save(str(output_path))
print(f"  Saved to: {output_path}")

src_doc.close()
output_doc.close()

# Verify
verify_doc = fitz.open(str(output_path))
print(f"  Verified pages: {len(verify_doc)}")
verify_doc.close()

# Now test the writer
print("\nTesting SafePDFWriter...")

def mock_translate(text):
    return f"[AR] {text}"

writer = SafePDFWriter()
result = writer.write_bilingual(
    pdf_data,
    Path("outputs/test_writer_bilingual.pdf"),
    mock_translate,
    source_lang="en",
    target_lang="ar"
)

print(f"  Success: {result.success}")
print(f"  Pages written: {result.pages_written}")
print(f"  Errors: {result.errors}")
print(f"  Warnings: {result.warnings}")

if result.success:
    verify_doc = fitz.open("outputs/test_writer_bilingual.pdf")
    print(f"  Verified pages: {len(verify_doc)}")
    verify_doc.close()
