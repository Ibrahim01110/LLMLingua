"""Debug SafePDFWriter."""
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
print(f"  len(pdf_data.pages): {len(pdf_data.pages)}")

# Debug the writer step by step
print("\nDebugging SafePDFWriter...")

output_doc = fitz.open()
print(f"  Created output_doc: {len(output_doc)} pages")

is_rtl_target = True  # Arabic
blocks_processed = 0

for i, page_data in enumerate(pdf_data.pages):
    print(f"\n  Processing page {i}:")
    print(f"    page_data.index: {page_data.index}")
    print(f"    page_data.width: {page_data.width}")
    print(f"    page_data.height: {page_data.height}")
    print(f"    page_data.blocks: {len(page_data.blocks)}")
    
    # Add original page
    print(f"    Adding original page from {pdf_data.source_path}...")
    try:
        src_doc = fitz.open(pdf_data.source_path)
        print(f"    Source doc has {len(src_doc)} pages")
        output_doc.insert_pdf(src_doc, from_page=page_data.index, to_page=page_data.index)
        print(f"    After insert: {len(output_doc)} pages")
        src_doc.close()
    except Exception as e:
        print(f"    ERROR inserting: {e}")
    
    # Add translated page
    print(f"    Adding translated page...")
    try:
        new_page = output_doc.new_page(width=page_data.width, height=page_data.height)
        print(f"    After new_page: {len(output_doc)} pages")
    except Exception as e:
        print(f"    ERROR creating new page: {e}")

print(f"\nFinal output_doc pages: {len(output_doc)}")

# Save
output_path = Path("outputs/test_debug_bilingual.pdf")
if len(output_doc) > 0:
    output_doc.save(str(output_path))
    print(f"Saved to: {output_path}")
else:
    print("ERROR: No pages to save!")

output_doc.close()
