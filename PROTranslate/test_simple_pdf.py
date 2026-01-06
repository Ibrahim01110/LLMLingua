"""Simple PDF test."""
import fitz
from pathlib import Path

# Create output
output_path = Path("outputs/test_simple.pdf")

# Create new PDF
doc = fitz.open()

# Add a page
page = doc.new_page(width=612, height=792)

# Add text
page.insert_text((50, 50), "Hello World!", fontsize=24)

# Save
doc.save(str(output_path))
doc.close()

print(f"Created: {output_path}")

# Verify
doc2 = fitz.open(str(output_path))
print(f"Pages: {len(doc2)}")
doc2.close()
