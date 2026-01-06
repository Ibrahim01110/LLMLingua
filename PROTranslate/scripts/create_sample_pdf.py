"""
Script to create sample PDF files for testing.
Generates both text-based and scanned-like PDFs.
"""

import fitz  # PyMuPDF
from pathlib import Path


def create_text_based_pdf(output_path: Path):
    """Create a simple text-based PDF for testing."""
    doc = fitz.open()
    
    # Page 1: Title page
    page = doc.new_page(width=612, height=792)  # Letter size
    
    # Add title
    page.insert_text(
        (72, 100),
        "Sample Document for Translation",
        fontsize=24,
        fontname="helv"
    )
    
    # Add subtitle
    page.insert_text(
        (72, 140),
        "English to Arabic Translation Test",
        fontsize=14,
        fontname="helv"
    )
    
    # Add body text
    body_text = """
This is a sample document created for testing the PDF translation system.
It contains multiple paragraphs of text that should be extracted and translated.

The document includes:
- Regular paragraphs
- A numbered list
- Some technical content

Numbers and measurements should be preserved: 42.5%, $1,234.56, 100km/h.
URLs should also be preserved: https://example.com/test
Email addresses too: test@example.com
"""
    
    y_pos = 200
    for line in body_text.strip().split('\n'):
        if line.strip():
            page.insert_text(
                (72, y_pos),
                line.strip(),
                fontsize=11,
                fontname="helv"
            )
        y_pos += 16
    
    # Page 2: More content
    page2 = doc.new_page(width=612, height=792)
    
    page2.insert_text(
        (72, 100),
        "Chapter 2: Technical Content",
        fontsize=18,
        fontname="helv"
    )
    
    technical_text = """
This section contains technical content that requires careful translation.

Mathematical expressions like E=mc² should be handled carefully.
Chemical formulas such as H₂O and CO₂ are also important.

The system should preserve:
1. Scientific notation: 6.022 × 10²³
2. Units of measurement: 25°C, 101.3 kPa
3. Code snippets: function_name()
4. Citations: [Smith et al., 2023]

Arabic text support is essential for bidirectional content.
The RTL (Right-to-Left) rendering must work correctly.
"""
    
    y_pos = 150
    for line in technical_text.strip().split('\n'):
        if line.strip():
            page2.insert_text(
                (72, y_pos),
                line.strip(),
                fontsize=11,
                fontname="helv"
            )
        y_pos += 16
    
    # Save the document
    doc.save(str(output_path))
    doc.close()
    print(f"Created text-based PDF: {output_path}")


def create_slide_like_pdf(output_path: Path):
    """Create a slide-like PDF (landscape, low word density)."""
    doc = fitz.open()
    
    # Slide 1: Title slide
    page = doc.new_page(width=792, height=612)  # Landscape
    
    # Large title
    page.insert_text(
        (100, 200),
        "Presentation Title",
        fontsize=36,
        fontname="helv"
    )
    
    # Subtitle
    page.insert_text(
        (100, 260),
        "Subtitle Goes Here",
        fontsize=18,
        fontname="helv"
    )
    
    # Slide 2: Content slide
    page2 = doc.new_page(width=792, height=612)
    
    page2.insert_text(
        (50, 80),
        "Key Points",
        fontsize=28,
        fontname="helv"
    )
    
    points = [
        "• First important point",
        "• Second important point",
        "• Third important point",
        "• Fourth important point"
    ]
    
    y_pos = 150
    for point in points:
        page2.insert_text(
            (70, y_pos),
            point,
            fontsize=18,
            fontname="helv"
        )
        y_pos += 50
    
    # Slide 3: Another content slide
    page3 = doc.new_page(width=792, height=612)
    
    page3.insert_text(
        (50, 80),
        "Summary",
        fontsize=28,
        fontname="helv"
    )
    
    page3.insert_text(
        (70, 150),
        "This presentation covered the main topics.",
        fontsize=16,
        fontname="helv"
    )
    
    page3.insert_text(
        (70, 200),
        "Questions?",
        fontsize=20,
        fontname="helv"
    )
    
    # Save the document
    doc.save(str(output_path))
    doc.close()
    print(f"Created slide-like PDF: {output_path}")


def create_scanned_like_pdf(output_path: Path):
    """
    Create a PDF that simulates a scanned document.
    This has minimal extractable text and large images.
    """
    doc = fitz.open()
    
    # Create a page with mostly image content
    page = doc.new_page(width=612, height=792)
    
    # Create a simple image (gray rectangle to simulate scanned content)
    # In a real scanned PDF, this would be an actual scanned image
    rect = fitz.Rect(50, 50, 562, 742)
    page.draw_rect(rect, color=(0.9, 0.9, 0.9), fill=(0.95, 0.95, 0.95))
    
    # Add very minimal text (simulating OCR not being run)
    # Real scanned PDFs often have no extractable text at all
    page.insert_text(
        (60, 70),
        ".",  # Minimal text marker
        fontsize=1,
        fontname="helv"
    )
    
    # Page 2: Another "scanned" page
    page2 = doc.new_page(width=612, height=792)
    rect2 = fitz.Rect(50, 50, 562, 742)
    page2.draw_rect(rect2, color=(0.9, 0.9, 0.9), fill=(0.95, 0.95, 0.95))
    
    # Save the document
    doc.save(str(output_path))
    doc.close()
    print(f"Created scanned-like PDF: {output_path}")


def main():
    """Create all sample PDFs."""
    input_dir = Path("data/input")
    input_dir.mkdir(parents=True, exist_ok=True)
    
    # Create text-based PDF
    create_text_based_pdf(input_dir / "sample_text.pdf")
    
    # Create slide-like PDF
    create_slide_like_pdf(input_dir / "sample_slides.pdf")
    
    # Create scanned-like PDF
    create_scanned_like_pdf(input_dir / "sample_scanned.pdf")
    
    print("\nAll sample PDFs created successfully!")
    print(f"Location: {input_dir.absolute()}")


if __name__ == "__main__":
    main()
