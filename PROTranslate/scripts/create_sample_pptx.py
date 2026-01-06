"""
Script to create a sample PPTX file for testing.
Creates a simple presentation with title and body text.
"""

from pathlib import Path
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.enum.text import PP_ALIGN


def create_sample_pptx():
    """Create a sample PPTX file with test content."""
    
    # Create presentation
    prs = Presentation()
    prs.slide_width = Inches(10)
    prs.slide_height = Inches(7.5)
    
    # Get blank layout
    blank_layout = prs.slide_layouts[6]  # Blank layout
    
    # =========================================================================
    # Slide 1: English content for EN→AR testing
    # =========================================================================
    slide1 = prs.slides.add_slide(blank_layout)
    
    # Title
    title_box = slide1.shapes.add_textbox(
        Inches(0.5), Inches(0.5), Inches(9), Inches(1)
    )
    title_frame = title_box.text_frame
    title_para = title_frame.paragraphs[0]
    title_run = title_para.add_run()
    title_run.text = "Introduction to Machine Learning"
    title_run.font.size = Pt(32)
    title_run.font.bold = True
    
    # Body text with numbers and technical terms
    body_box = slide1.shapes.add_textbox(
        Inches(0.5), Inches(1.8), Inches(9), Inches(4)
    )
    body_frame = body_box.text_frame
    body_frame.word_wrap = True
    
    body_para = body_frame.paragraphs[0]
    body_run = body_para.add_run()
    body_run.text = (
        "Machine learning is a subset of artificial intelligence (AI) that "
        "enables systems to learn from data. Key statistics:\n\n"
        "• Accuracy rate: 95.7%\n"
        "• Training samples: 10,000\n"
        "• Model parameters: α=0.01, β=0.9\n"
        "• Reference: [Smith2023]\n\n"
        "For more information, visit https://example.com/ml-guide"
    )
    body_run.font.size = Pt(18)
    
    # =========================================================================
    # Slide 2: More English content with equations
    # =========================================================================
    slide2 = prs.slides.add_slide(blank_layout)
    
    # Title
    title_box2 = slide2.shapes.add_textbox(
        Inches(0.5), Inches(0.5), Inches(9), Inches(1)
    )
    title_frame2 = title_box2.text_frame
    title_para2 = title_frame2.paragraphs[0]
    title_run2 = title_para2.add_run()
    title_run2.text = "Mathematical Foundations"
    title_run2.font.size = Pt(32)
    title_run2.font.bold = True
    
    # Body with math symbols
    body_box2 = slide2.shapes.add_textbox(
        Inches(0.5), Inches(1.8), Inches(9), Inches(4)
    )
    body_frame2 = body_box2.text_frame
    body_frame2.word_wrap = True
    
    body_para2 = body_frame2.paragraphs[0]
    body_run2 = body_para2.add_run()
    body_run2.text = (
        "The gradient descent algorithm minimizes the loss function:\n\n"
        "θ = θ - α∇J(θ)\n\n"
        "Where:\n"
        "• θ represents model parameters\n"
        "• α is the learning rate (typically 0.001 ≤ α ≤ 0.1)\n"
        "• ∇J(θ) is the gradient of the cost function\n\n"
        "Convergence is achieved when |J(θₙ) - J(θₙ₋₁)| < ε"
    )
    body_run2.font.size = Pt(18)
    
    # =========================================================================
    # Save the presentation
    # =========================================================================
    output_dir = Path("data/input")
    output_dir.mkdir(parents=True, exist_ok=True)
    
    output_path = output_dir / "sample_text.pptx"
    prs.save(str(output_path))
    
    print(f"✓ Created sample PPTX: {output_path}")
    print(f"  - 2 slides")
    print(f"  - English content for EN→AR testing")
    print(f"  - Includes: numbers, percentages, Greek letters, URLs, citations")
    
    return output_path


def create_arabic_sample_pptx():
    """Create a sample PPTX file with Arabic content for AR→EN testing."""
    
    # Create presentation
    prs = Presentation()
    prs.slide_width = Inches(10)
    prs.slide_height = Inches(7.5)
    
    # Get blank layout
    blank_layout = prs.slide_layouts[6]
    
    # =========================================================================
    # Slide 1: Arabic content
    # =========================================================================
    slide1 = prs.slides.add_slide(blank_layout)
    
    # Title (Arabic)
    title_box = slide1.shapes.add_textbox(
        Inches(0.5), Inches(0.5), Inches(9), Inches(1)
    )
    title_frame = title_box.text_frame
    title_para = title_frame.paragraphs[0]
    title_para.alignment = PP_ALIGN.RIGHT
    title_run = title_para.add_run()
    title_run.text = "مقدمة في التعلم الآلي"
    title_run.font.size = Pt(32)
    title_run.font.bold = True
    
    # Body text (Arabic with numbers)
    body_box = slide1.shapes.add_textbox(
        Inches(0.5), Inches(1.8), Inches(9), Inches(4)
    )
    body_frame = body_box.text_frame
    body_frame.word_wrap = True
    
    body_para = body_frame.paragraphs[0]
    body_para.alignment = PP_ALIGN.RIGHT
    body_run = body_para.add_run()
    body_run.text = (
        "التعلم الآلي هو فرع من الذكاء الاصطناعي.\n\n"
        "• نسبة الدقة: 95.7%\n"
        "• عينات التدريب: 10,000\n"
        "• المرجع: [أحمد2023]"
    )
    body_run.font.size = Pt(18)
    
    # =========================================================================
    # Save the presentation
    # =========================================================================
    output_dir = Path("data/input")
    output_dir.mkdir(parents=True, exist_ok=True)
    
    output_path = output_dir / "sample_arabic.pptx"
    prs.save(str(output_path))
    
    print(f"✓ Created Arabic sample PPTX: {output_path}")
    print(f"  - 1 slide")
    print(f"  - Arabic content for AR→EN testing")
    
    return output_path


if __name__ == "__main__":
    create_sample_pptx()
    create_arabic_sample_pptx()
