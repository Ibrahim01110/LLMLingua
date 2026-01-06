# TranslateProject

Academic translation system with layout preservation for PPTX, PDF, and DOCX documents.

## Project Goal

TranslateProject is a production-grade translation system designed for academic and technical documents, with a focus on:

- **Meaning + Layout Preservation**: Never break document structure, equations, tables, charts, or citations
- **Bidirectional EN↔AR Translation**: Full support for English-Arabic and Arabic-English with proper RTL rendering
- **Multiple Output Modes**: Bilingual (source + translation) or target-only clean output
- **Quality Assurance**: Mandatory QA reporting with numeric/symbol invariance checks
- **Token Optimization**: Semantic caching and glossary injection to reduce API costs

## Supported Formats

- **PPTX**: PowerPoint presentations (text, tables, images, charts)
- **PDF**: Text-based and scanned PDFs (with OCR support)
- **DOCX**: Word documents (paragraphs, tables, equations, images)

## Supported Translation Directions

- **English → Arabic** (EN→AR)
- **Arabic → English** (AR→EN)
- **Auto-detection**: Conservative language detection with user confirmation when uncertain

## Output Modes

1. **Bilingual Mode** (default, safest):
   - Preserves source text (never deletes)
   - Adds translation alongside or after source
   - Page-after-page layout (source page, then translated page)

2. **Target-Only Mode**:
   - Clean academic output in target language only
   - Semantic rebuild for optimal layout
   - Maintains citations, equations, and formatting

## Non-Negotiables

These are **mandatory requirements** that must never be violated:

1. ✅ **Bilingual mode preserves source text** (no deletion)
2. ✅ **Arabic RTL renders correctly** (reshaping + bidi + proper fonts)
3. ✅ **Numeric/symbol invariance** (numbers, units, %, LaTeX, equations, URLs, citations, code, formulas, symbols like ≥ ≤ α β must be preserved exactly)
4. ✅ **No text overflow** (or safe fallback logged in QA report)
5. ✅ **Tables are cell-by-cell** (never reorder, preserve formats/units)
6. ✅ **QA report mandatory** (outputs/qa_report.json must be generated)
7. ✅ **No source text compression** (never alter source to reduce tokens)

## Phased Delivery Contract

### Phase 0: Scaffold & Dependencies ✅ (Current)
**Acceptance Criteria:**
- [x] Full directory structure created
- [x] Tiered requirements files (core, dev, optional, gpu)
- [x] Documentation (README, DEPENDENCIES, QA_CHECKLIST, GOVERNANCE)
- [x] .env.example with all configuration variables
- [x] outputs/qa_report.json schema initialized
- [x] Verification script for optional dependencies

### Phase 1: PPTX Text Bilingual + RTL + Basic Auto-fit
**Acceptance Criteria:**
- [ ] Parse PPTX text boxes and paragraphs
- [ ] MockTranslator (no API calls, returns "[TRANSLATED: {text}]")
- [ ] Arabic reshaping + bidi rendering
- [ ] Basic text auto-fit (reduce font size if overflow)
- [ ] Bilingual output: source slide, then translated slide
- [ ] QA report: no overflow or logged fallback
- [ ] Source text preserved exactly

### Phase 2: PPTX Tables + Images (Captions Only)
**Acceptance Criteria:**
- [ ] Cell-by-cell table translation
- [ ] Numeric/symbol invariance checks
- [ ] Image caption extraction and translation
- [ ] Captions added below images (no inpainting yet)
- [ ] QA report: table summary, numeric checks

### Phase 3: PDF Text Bilingual (Page-after-Page)
**Acceptance Criteria:**
- [ ] Parse PDF text blocks (pymupdf)
- [ ] Bilingual output: source page, then translated page
- [ ] RTL support for Arabic output
- [ ] No same-page overlay (too risky initially)
- [ ] QA report: page-level decisions

### Phase 4: DOCX Support + Semantic Rebuild
**Acceptance Criteria:**
- [ ] Parse DOCX paragraphs, tables, equations
- [ ] Semantic rebuild method for target-only mode
- [ ] Router: auto-select strict_preserve vs semantic_rebuild
- [ ] QA report: router decisions logged

### Phase 5: Advanced OCR + Layout Parsing
**Acceptance Criteria:**
- [ ] Scanned PDF support (OCR)
- [ ] Layout parsing (docling/surya)
- [ ] Table reconstruction from images
- [ ] Chart extraction (optional)
- [ ] QA report: OCR confidence, layout decisions

### Phase 6: Token Optimization + API Integration
**Acceptance Criteria:**
- [ ] Semantic cache (SQLite/Redis)
- [ ] Glossary injection (global + document-extracted)
- [ ] Prompt compression (LLMLingua, instructions only)
- [ ] OpenAI API integration (optional)
- [ ] QA report: cache hits, token usage

## Setup Instructions

### 1. Create Virtual Environment

```bash
# Windows
python -m venv venv
venv\Scripts\activate

# Linux/Mac
python3 -m venv venv
source venv/bin/activate
```

### 2. Update pip

```bash
python -m pip install --upgrade pip
```

### 3. Install Core Dependencies

```bash
pip install -r requirements.txt
```

### 4. Install Development Tools (Optional)

```bash
pip install -r requirements-dev.txt
```

### 5. Install Advanced Features (Optional)

```bash
# Verify package names first
python scripts/verify_optional_deps.py

# Install optional dependencies
pip install -r requirements-optional.txt
```

### 6. GPU Setup (Optional)

For GPU acceleration, see `requirements-gpu.txt` for PyTorch+CUDA installation instructions.

### 7. Configure Environment

```bash
# Copy environment template
copy .env.example .env  # Windows
cp .env.example .env    # Linux/Mac

# Edit .env with your settings (API keys, etc.)
```

## How to Run a Minimal Smoke Test

```bash
# Phase 1+ (when implemented)
python -m src.cli translate input.pptx --output output.pptx --mode bilingual

# Check QA report
type outputs\qa_report.json  # Windows
cat outputs/qa_report.json   # Linux/Mac
```

## QA Reporting

Every translation run generates a QA report at `outputs/qa_report.json` containing:

- **Metadata**: Input/output files, languages, processing time
- **Router Decisions**: Which method was used per page/slide
- **Counts**: Text blocks, tables, images, charts processed
- **Overflow Detection**: Pages with text overflow and fallback actions
- **Numeric Checks**: Verification that numbers/symbols were preserved
- **OCR Summary**: OCR engine used, confidence scores
- **Table Summary**: Cell-by-cell vs OCR-reconstructed tables
- **Warnings/Fallbacks/Errors**: All issues logged

See `docs/QA_CHECKLIST.md` for manual verification steps.

## Project Structure

```
TranslateProject/
├── src/                      # Source code
│   ├── cli/                  # Command-line interface
│   ├── core/                 # Core translation logic
│   ├── formats/              # Format-specific parsers/writers
│   │   ├── pptx/            # PowerPoint support
│   │   ├── docx/            # Word support
│   │   └── pdf/             # PDF support
│   ├── pipeline/             # Translation pipeline
│   ├── qa/                   # Quality assurance
│   ├── utils/                # Utilities (RTL, text_fit, invariants)
│   ├── cache/                # Semantic caching
│   ├── glossary/             # Glossary management
│   ├── ocr/                  # OCR engines
│   └── render/               # Rendering utilities
├── tests/                    # Test suite
├── docs/                     # Documentation
│   ├── DEPENDENCIES.md       # Dependency guide
│   ├── QA_CHECKLIST.md       # QA verification checklist
│   └── GOVERNANCE.md         # Project governance
├── outputs/                  # QA reports and logs
├── data/                     # Input/output data
│   ├── input/               # Input documents
│   └── output/              # Translated documents
├── logs/                     # Application logs
├── config/                   # Configuration files
├── scripts/                  # Utility scripts
├── requirements.txt          # Core dependencies
├── requirements-dev.txt      # Development tools
├── requirements-optional.txt # Advanced features
├── requirements-gpu.txt      # GPU setup guide
└── .env.example             # Environment template
```

## Documentation

- **[DEPENDENCIES.md](docs/DEPENDENCIES.md)**: Detailed dependency guide with GPU setup
- **[QA_CHECKLIST.md](docs/QA_CHECKLIST.md)**: Manual verification checklist
- **[GOVERNANCE.md](docs/GOVERNANCE.md)**: Project governance and decision log

## Security

- **Never commit secrets**: API keys, tokens, passwords must be in `.env` (gitignored)
- **No external calls in Phase 0-1**: MockTranslator only (no API calls)
- **Environment variables only**: All sensitive config via `.env` file

## License

[To be determined]

## Contributing

[To be determined]

---

**Current Phase**: Phase 0 (Scaffold Complete) ✅  
**Next Phase**: Phase 1 (PPTX Text Bilingual + RTL)
