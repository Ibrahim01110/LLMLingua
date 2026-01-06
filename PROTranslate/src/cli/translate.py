"""
TranslateProject - CLI Translation Command
===========================================
Typer-based CLI for document translation.
Supports PPTX and PDF formats with multiple export strategies.
"""

import sys
from pathlib import Path
from typing import Optional
from enum import Enum

import typer
from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from src.core.translator import get_translator, TranslationDirection
from config.settings import get_settings
from src.formats.pptx.parser import parse_pptx
from src.formats.pptx.writer import write_pptx, OutputMode
from src.qa.report import create_report_manager

# Initialize Typer app and Rich console
app = typer.Typer(
    name="translate",
    help="TranslateProject - Academic Document Translation System",
    add_completion=False
)
console = Console()


class DirectionChoice(str, Enum):
    """Translation direction choices."""
    en2ar = "en2ar"
    ar2en = "ar2en"


class ModeChoice(str, Enum):
    """Output mode choices."""
    bilingual = "bilingual"
    target_only = "target-only"


class FormatChoice(str, Enum):
    """Supported format choices."""
    pptx = "pptx"
    pdf = "pdf"
    # docx = "docx"  # Future


class PDFStrategyChoice(str, Enum):
    """PDF export strategy choices."""
    auto = "auto"
    safe = "safe"
    rebuild = "rebuild"
    convert_docx = "convert-docx"
    convert_pptx = "convert-pptx"


class PDFTablesChoice(str, Enum):
    """PDF table handling choices."""
    auto = "auto"
    docling = "docling"
    none = "none"


class PDFImagesChoice(str, Enum):
    """PDF image handling choices."""
    none = "none"
    caption = "caption"
    mask = "mask"


def validate_input_file(path: Path, format_type: str) -> bool:
    """Validate that input file exists and has correct extension."""
    if not path.exists():
        console.print(f"[red]Error:[/red] Input file not found: {path}")
        return False
    
    expected_ext = f".{format_type}"
    if path.suffix.lower() != expected_ext:
        console.print(
            f"[red]Error:[/red] Expected {expected_ext} file, got {path.suffix}"
        )
        return False
    
    return True


def validate_pdf_output_extension(strategy: PDFStrategyChoice, output_path: Path) -> tuple[bool, str]:
    """
    Validate that output extension matches PDF strategy.
    
    Returns:
        Tuple of (is_valid, error_message)
    """
    actual_ext = output_path.suffix.lower()
    
    # Determine expected extension based on strategy
    if strategy in (PDFStrategyChoice.auto, PDFStrategyChoice.safe, PDFStrategyChoice.rebuild):
        expected_ext = ".pdf"
    elif strategy == PDFStrategyChoice.convert_docx:
        expected_ext = ".docx"
    elif strategy == PDFStrategyChoice.convert_pptx:
        expected_ext = ".pptx"
    else:
        expected_ext = ".pdf"
    
    if actual_ext != expected_ext:
        return False, (
            f"Output extension '{actual_ext}' does not match strategy '{strategy.value}'. "
            f"Expected extension: '{expected_ext}'"
        )
    
    return True, ""


def get_pdf_output_extension(strategy: PDFStrategyChoice) -> str:
    """Get the appropriate output extension for a PDF strategy."""
    if strategy in (PDFStrategyChoice.auto, PDFStrategyChoice.safe, PDFStrategyChoice.rebuild):
        return ".pdf"
    elif strategy == PDFStrategyChoice.convert_docx:
        return ".docx"
    elif strategy == PDFStrategyChoice.convert_pptx:
        return ".pptx"
    return ".pdf"


def get_default_output_path(
    input_path: Path, 
    mode: str, 
    direction: str,
    pdf_strategy: Optional[PDFStrategyChoice] = None
) -> Path:
    """Generate default output path in outputs/ directory."""
    outputs_dir = Path("outputs")
    outputs_dir.mkdir(exist_ok=True)
    
    stem = input_path.stem
    
    # Determine suffix based on format and PDF strategy
    if input_path.suffix.lower() == ".pdf" and pdf_strategy:
        suffix = get_pdf_output_extension(pdf_strategy)
    else:
        suffix = input_path.suffix
    
    # Add mode and direction to filename
    output_name = f"{stem}_{mode}_{direction}{suffix}"
    return outputs_dir / output_name


@app.command()
def translate(
    input_file: Path = typer.Argument(
        ...,
        help="Path to input file (PPTX or PDF)",
        exists=False  # We validate manually for better error messages
    ),
    output: Optional[Path] = typer.Option(
        None,
        "--out", "-o",
        help="Output file path (default: outputs/<input>_<mode>_<dir>.<ext>)"
    ),
    mode: ModeChoice = typer.Option(
        ModeChoice.bilingual,
        "--mode", "-m",
        help="Output mode: bilingual (source+translation) or target-only"
    ),
    direction: DirectionChoice = typer.Option(
        DirectionChoice.en2ar,
        "--dir", "-d",
        help="Translation direction: en2ar or ar2en"
    ),
    format_type: FormatChoice = typer.Option(
        FormatChoice.pptx,
        "--format", "-f",
        help="Input format: pptx or pdf"
    ),
    pdf_strategy: PDFStrategyChoice = typer.Option(
        PDFStrategyChoice.auto,
        "--pdf-strategy", "-ps",
        help="PDF export strategy: auto, safe, rebuild, convert-docx, convert-pptx"
    ),
    pdf_tables: PDFTablesChoice = typer.Option(
        PDFTablesChoice.auto,
        "--pdf-tables",
        help="PDF table handling: auto, docling, none"
    ),
    pdf_images: PDFImagesChoice = typer.Option(
        PDFImagesChoice.caption,
        "--pdf-images",
        help="PDF image handling: none, caption, mask"
    ),
    translator: str = typer.Option(
        "mock",
        "--translator", "-t",
        help="Translator type: mock (default) or api"
    ),
    provider: str = typer.Option(
        "openai",
        "--provider",
        help="API provider: openai or openai_compatible"
    ),
    base_url: Optional[str] = typer.Option(
        None,
        "--base-url",
        help="Base URL for openai_compatible provider"
    ),
    model: str = typer.Option(
        "gpt-3.5-turbo",
        "--model",
        help="Model name for API translation"
    ),
    cache: bool = typer.Option(
        True,
        "--cache/--no-cache",
        help="Enable/disable translation caching"
    ),
    glossary: Optional[Path] = typer.Option(
        None,
        "--glossary",
        help="Path to glossary file (JSON format)"
    ),
    verbose: bool = typer.Option(
        False,
        "--verbose", "-v",
        help="Show detailed progress information"
    )
):
    """
    Translate a document from one language to another.
    
    Supports PPTX and PDF formats with EN↔AR translation.
    
    PDF Strategy Options:
    
        auto:         Automatically select best strategy based on PDF content
        safe:         PDF→PDF (page-after-page bilingual or target-only rebuilt)
        rebuild:      PDF→PDF (clean rebuild without overlay)
        convert-docx: PDF→DOCX (semantic rebuild for editability)
        convert-pptx: PDF→PPTX (slide conversion for presentations)
    
    Examples:
    
        translate input.pptx --mode bilingual --dir en2ar
        
        translate input.pptx -o output.pptx -m target-only -d ar2en
        
        translate input.pdf --pdf-strategy safe --mode bilingual
        
        translate input.pdf --pdf-strategy convert-docx -o output.docx
    """
    # Validate input file
    if not validate_input_file(input_file, format_type.value):
        raise typer.Exit(1)
    
    # Determine output path
    output_path = output or get_default_output_path(
        input_file, mode.value, direction.value,
        pdf_strategy if format_type == FormatChoice.pdf else None
    )
    
    # Validate PDF output extension if PDF format
    if format_type == FormatChoice.pdf and output:
        is_valid, error_msg = validate_pdf_output_extension(pdf_strategy, output_path)
        if not is_valid:
            console.print(f"[red]Error:[/red] {error_msg}")
            raise typer.Exit(1)
    
    # Display configuration
    config_text = (
        f"Input:     {input_file}\n"
        f"Output:    {output_path}\n"
        f"Mode:      {mode.value}\n"
        f"Direction: {direction.value}\n"
        f"Format:    {format_type.value}"
    )
    
    if format_type == FormatChoice.pdf:
        config_text += f"\nPDF Strategy: {pdf_strategy.value}"
    
    title = "TranslateProject - "
    if format_type == FormatChoice.pptx:
        title += "Phase 1 PPTX Translation"
    else:
        title += "Phase 4 PDF Translation"
    
    console.print(Panel(
        f"[bold]{title}[/bold]\n\n{config_text}",
        title="Configuration",
        border_style="blue"
    ))
    
    # Initialize QA report
    qa_manager = create_report_manager()
    qa_manager.start_processing(
        input_file=str(input_file),
        output_file=str(output_path),
        direction=direction.value,
        mode=mode.value,
        format_type=format_type.value
    )
    
    try:
        # Route to appropriate handler based on format
        if format_type == FormatChoice.pptx:
            _process_pptx(
                input_file, output_path, mode, direction,
                translator, qa_manager, verbose, console
            )
        elif format_type == FormatChoice.pdf:
            _process_pdf(
                input_file, output_path, mode, direction,
                pdf_strategy, pdf_tables, pdf_images, qa_manager, verbose, console
            )
            
    except FileNotFoundError as e:
        qa_manager.add_error(str(e))
        qa_manager.finalize()
        qa_manager.save()
        console.print(f"[red]Error:[/red] {e}")
        raise typer.Exit(1)
        
    except Exception as e:
        qa_manager.add_error(str(e))
        qa_manager.finalize()
        qa_manager.save()
        console.print(f"[red]Unexpected error:[/red] {e}")
        if verbose:
            console.print_exception()
        raise typer.Exit(1)


def _process_pptx(
    input_file: Path,
    output_path: Path,
    mode: ModeChoice,
    direction: DirectionChoice,
    translator: str,
    qa_manager,
    verbose: bool,
    console: Console
):
    """Process PPTX file translation."""
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console
    ) as progress:
        
        # Step 1: Parse input
        task = progress.add_task("Parsing PPTX...", total=None)
        pres_data = parse_pptx(input_file)
        progress.update(task, completed=True)
        
        if verbose:
            console.print(
                f"  Found {pres_data.slide_count} slides, "
                f"{pres_data.total_text_blocks} text blocks"
            )
        
        # Update QA with block counts
        qa_manager.set_text_block_count(
            total=pres_data.total_text_blocks,
            translated=0,  # Will be updated after writing
            skipped=0
        )
        
        # Step 2: Initialize translator
        progress.add_task("Initializing translator...", total=None)
        translator = get_translator(translator)
        
        # Convert enums to internal types
        trans_direction = (
            TranslationDirection.EN2AR 
            if direction == DirectionChoice.en2ar 
            else TranslationDirection.AR2EN
        )
        output_mode = (
            OutputMode.BILINGUAL 
            if mode == ModeChoice.bilingual 
            else OutputMode.TARGET_ONLY
        )
        
        # Step 3: Write translated output
        task = progress.add_task("Translating and writing...", total=None)
        result = write_pptx(
            pres_data,
            output_path,
            translator,
            trans_direction,
            output_mode
        )
        progress.update(task, completed=True)
    
    # Update QA report with results
    qa_manager.update_from_write_result(result)
    qa_manager.set_text_block_count(
        total=pres_data.total_text_blocks,
        translated=result.blocks_translated,
        skipped=pres_data.total_text_blocks - result.blocks_translated
    )
    
    # Finalize and save QA report
    qa_manager.finalize()
    qa_manager.save()
    
    # Display results
    if result.success:
        console.print(Panel(
            f"[green]✓ Translation completed successfully![/green]\n\n"
            f"Slides processed:    {result.slides_processed}\n"
            f"Blocks translated:   {result.blocks_translated}\n"
            f"Overflow events:     {len(result.overflow_events)}\n"
            f"Warnings:            {len(result.warnings)}\n\n"
            f"Output saved to: [bold]{output_path}[/bold]\n"
            f"QA report saved to: [bold]outputs/qa_report.json[/bold]",
            title="Results",
            border_style="green"
        ))
        
        # Show overflow details if any
        if result.overflow_events and verbose:
            console.print("\n[yellow]Overflow Events:[/yellow]")
            for event in result.overflow_events:
                console.print(
                    f"  Slide {event.slide_index}: "
                    f"{event.fallback_used} - {event.details}"
                )
        
        # Show warnings if any
        if result.warnings:
            console.print("\n[yellow]Warnings:[/yellow]")
            for warning in result.warnings:
                console.print(f"  • {warning}")
    else:
        console.print(Panel(
            f"[red]✗ Translation failed![/red]\n\n"
            f"Errors:\n" + "\n".join(f"  • {e}" for e in result.errors),
            title="Error",
            border_style="red"
        ))
        raise typer.Exit(1)


def _process_pdf(
    input_file: Path,
    output_path: Path,
    mode: ModeChoice,
    direction: DirectionChoice,
    pdf_strategy: PDFStrategyChoice,
    pdf_tables: PDFTablesChoice,
    pdf_images: PDFImagesChoice,
    qa_manager,
    verbose: bool,
    console: Console
):
    """Process PDF file translation with strategy selection."""
    # Import PDF modules
    from src.formats.pdf import (
        classify_pdf, parse_pdf, select_pdf_strategy,
        PDFStrategy, write_safe_pdf, write_docx_rebuild, write_pptx_convert
    )
    
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console
    ) as progress:
        
        # Step 1: Classify PDF
        task = progress.add_task("Classifying PDF...", total=None)
        classifier_result = classify_pdf(input_file)
        progress.update(task, completed=True)
        
        if verbose:
            console.print(f"  Scanned: {classifier_result.is_scanned}")
            console.print(f"  Slide-like: {classifier_result.is_slide_like}")
            for note in classifier_result.confidence_notes:
                console.print(f"  • {note}")
        
        # Update QA with classifier info
        qa_manager.update_pdf_classifier(
            is_scanned=classifier_result.is_scanned,
            is_slide_like=classifier_result.is_slide_like,
            signals=classifier_result.to_dict()["signals"],
            confidence_notes=classifier_result.confidence_notes
        )
        
        # Step 2: Select strategy
        task = progress.add_task("Selecting strategy...", total=None)
        
        # Convert CLI enum to internal enum
        requested_strategy = PDFStrategy(pdf_strategy.value)
        
        strategy_decision = select_pdf_strategy(
            classifier_result,
            requested_strategy,
            output_mode=mode.value,
            prefer_editability=(pdf_strategy == PDFStrategyChoice.convert_docx)
        )
        progress.update(task, completed=True)
        
        if verbose:
            console.print(f"  Selected: {strategy_decision.selected_strategy.value}")
            console.print(f"  Reason: {strategy_decision.reason}")
        
        # Update QA with strategy info
        qa_manager.update_pdf_strategy(
            selected_strategy=strategy_decision.selected_strategy.value,
            strategy_reason=strategy_decision.reason,
            original_request=strategy_decision.original_request.value if strategy_decision.original_request else None,
            fallback_used=strategy_decision.fallback_used
        )
        
        # Add strategy warnings to QA
        for warning in strategy_decision.warnings:
            qa_manager.add_pdf_conversion_warning(warning)
            qa_manager.add_warning(warning)
        
        # Step 3: Parse PDF
        task = progress.add_task("Parsing PDF...", total=None)
        pdf_data = parse_pdf(input_file)
        progress.update(task, completed=True)
        
        if verbose:
            console.print(
                f"  Found {pdf_data.page_count} pages, "
                f"{pdf_data.total_text_blocks} text blocks"
            )
        
        # Update QA with extraction stats
        stats = pdf_data.get_extraction_stats()
        qa_manager.update_pdf_extraction_stats(
            pages=stats["pages"],
            blocks=stats["blocks"],
            text_blocks=stats["text_blocks"],
            text_chars=stats["text_chars"],
            images_detected=stats["images_detected"]
        )

        # Update QA with table and image summaries
        total_tables = sum(len(page.tables) for page in pdf_data.pages)
        total_images = sum(len(page.image_blocks) for page in pdf_data.pages)
        qa_manager.update_table_summary(
            detected=total_tables,
            translated=0,  # Will be updated after writing
            method="auto" if pdf_tables.value == "auto" else pdf_tables.value
        )
        qa_manager.update_image_summary(
            detected=total_images,
            captions_added=0,  # Will be updated after writing
            resized_count=0
        )
        
        # Add parser warnings
        for warning in pdf_data.warnings:
            qa_manager.add_warning(warning)
        
        # Step 4: Initialize translator
        progress.add_task("Initializing translator...", total=None)
        translator = get_translator("mock")
        
        # Create translate function
        source_lang = "en" if direction == DirectionChoice.en2ar else "ar"
        target_lang = "ar" if direction == DirectionChoice.en2ar else "en"
        
        def translate_func(text: str) -> str:
            return translator.translate(
                text,
                TranslationDirection.EN2AR if direction == DirectionChoice.en2ar else TranslationDirection.AR2EN
            )
        
        # Step 5: Write output based on strategy
        selected = strategy_decision.selected_strategy
        output_mode_str = mode.value.replace("-", "_")  # "target-only" -> "target_only"
        
        task = progress.add_task(f"Writing {selected.value} output...", total=None)
        
        if selected in (PDFStrategy.SAFE, PDFStrategy.REBUILD):
            write_result = write_safe_pdf(
                pdf_data,
                output_path,
                translate_func,
                mode=output_mode_str,
                source_lang=source_lang,
                target_lang=target_lang,
                pdf_tables=pdf_tables.value,
                pdf_images=pdf_images.value
            )
        elif selected == PDFStrategy.CONVERT_DOCX:
            write_result = write_docx_rebuild(
                pdf_data,
                output_path,
                translate_func,
                mode=output_mode_str,
                source_lang=source_lang,
                target_lang=target_lang
            )
        elif selected == PDFStrategy.CONVERT_PPTX:
            write_result = write_pptx_convert(
                pdf_data,
                output_path,
                translate_func,
                mode=output_mode_str,
                source_lang=source_lang,
                target_lang=target_lang
            )
        else:
            # Fallback to safe
            write_result = write_safe_pdf(
                pdf_data,
                output_path,
                translate_func,
                mode=output_mode_str,
                source_lang=source_lang,
                target_lang=target_lang
            )
            qa_manager.add_pdf_fallback(f"Fell back to safe strategy from {selected.value}")
        
        progress.update(task, completed=True)
    
    # Update QA with write result
    qa_manager.set_pdf_write_result(write_result.to_dict())
    
    # Add write warnings/errors
    for warning in write_result.warnings:
        qa_manager.add_warning(warning)
    for error in write_result.errors:
        qa_manager.add_error(error)
    
    # Finalize and save QA report
    qa_manager.finalize()
    qa_manager.save()
    
    # Display results
    if write_result.success:
        result_text = (
            f"[green]✓ PDF Translation completed successfully![/green]\n\n"
            f"Strategy used:       {strategy_decision.selected_strategy.value}\n"
            f"Pages processed:     {write_result.source_pages}\n"
        )
        
        if hasattr(write_result, 'pages_written'):
            result_text += f"Pages written:       {write_result.pages_written}\n"
        if hasattr(write_result, 'slides_written'):
            result_text += f"Slides written:      {write_result.slides_written}\n"
        if hasattr(write_result, 'paragraphs_written'):
            result_text += f"Paragraphs written:  {write_result.paragraphs_written}\n"
        
        result_text += (
            f"Blocks processed:    {write_result.blocks_processed}\n"
            f"Warnings:            {len(write_result.warnings)}\n\n"
            f"Output saved to: [bold]{output_path}[/bold]\n"
            f"QA report saved to: [bold]outputs/qa_report.json[/bold]"
        )
        
        console.print(Panel(
            result_text,
            title="Results",
            border_style="green"
        ))
        
        # Show classifier notes if verbose
        if verbose and classifier_result.confidence_notes:
            console.print("\n[blue]Classifier Notes:[/blue]")
            for note in classifier_result.confidence_notes:
                console.print(f"  • {note}")
        
        # Show warnings if any
        all_warnings = write_result.warnings + strategy_decision.warnings
        if all_warnings:
            console.print("\n[yellow]Warnings:[/yellow]")
            for warning in all_warnings:
                console.print(f"  • {warning}")
    else:
        console.print(Panel(
            f"[red]✗ PDF Translation failed![/red]\n\n"
            f"Errors:\n" + "\n".join(f"  • {e}" for e in write_result.errors),
            title="Error",
            border_style="red"
        ))
        raise typer.Exit(1)


@app.command()
def info():
    """Show information about TranslateProject."""
    console.print(Panel(
        "[bold]TranslateProject[/bold]\n\n"
        "A production-grade, academically specialized document translation system.\n\n"
        "[bold]Current Phase:[/bold] Phase 4 - PDF Support\n\n"
        "[bold]Supported Features:[/bold]\n"
        "  • PPTX text translation\n"
        "  • PDF translation with multiple export strategies:\n"
        "    - safe: PDF→PDF (page-after-page bilingual)\n"
        "    - convert-docx: PDF→DOCX (semantic rebuild)\n"
        "    - convert-pptx: PDF→PPTX (slide conversion)\n"
        "  • EN→AR and AR→EN directions\n"
        "  • Bilingual and target-only modes\n"
        "  • Arabic RTL support\n"
        "  • Overflow handling\n"
        "  • Invariant preservation (numbers, URLs, etc.)\n"
        "  • PDF document classification (scanned vs text-based)\n\n"
        "[bold]Coming Soon:[/bold]\n"
        "  • PPTX tables (Phase 2)\n"
        "  • DOCX support (Phase 3)\n"
        "  • OCR for images (Phase 5)",
        title="About",
        border_style="blue"
    ))


def main():
    """Entry point for the CLI."""
    app()


if __name__ == "__main__":
    main()
