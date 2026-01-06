#!/usr/bin/env python3
"""
Verify optional dependency package names on PyPI.

This script checks if optional dependencies can be resolved on PyPI
and reports their status. It does NOT install packages, only verifies names.

Usage:
    python scripts/verify_optional_deps.py

Exit code: Always 0 (does not break scaffold if verification fails)
"""

import subprocess
import sys
from datetime import datetime
from typing import Dict, Tuple


# Optional dependencies to verify (package_name: description)
OPTIONAL_DEPS = {
    "docling": "IBM DeepSearch SDK for PDF/DOCX layout analysis",
    "surya-ocr": "Multilingual OCR, layout, tables (90+ languages)",
    "llmlingua": "LLM prompt compression",
    "pytesseract": "Tesseract OCR wrapper",
    "easyocr": "Alternative OCR engine",
    "redis": "Redis Python client",
    "orjson": "Fast JSON serialization",
    "jsonschema": "JSON schema validation",
    "openai": "OpenAI API client",
    "langdetect": "Language detection",
    "matplotlib": "Chart plotting and rendering",
}


def verify_package(package_name: str) -> Tuple[bool, str]:
    """
    Verify if a package exists on PyPI using pip index.
    
    Args:
        package_name: Name of the package to verify
        
    Returns:
        Tuple of (success: bool, message: str)
    """
    try:
        # Use pip index versions to check if package exists
        result = subprocess.run(
            [sys.executable, "-m", "pip", "index", "versions", package_name],
            capture_output=True,
            text=True,
            timeout=10
        )
        
        if result.returncode == 0 and "Available versions:" in result.stdout:
            # Extract first available version
            lines = result.stdout.split('\n')
            for line in lines:
                if "Available versions:" in line:
                    versions = line.split("Available versions:")[1].strip()
                    first_version = versions.split(',')[0].strip() if versions else "unknown"
                    return True, f"✓ Verified (latest: {first_version})"
            return True, "✓ Verified (version unknown)"
        else:
            return False, f"✗ Not found on PyPI"
            
    except subprocess.TimeoutExpired:
        return False, "✗ Timeout (network issue?)"
    except Exception as e:
        return False, f"✗ Error: {str(e)}"


def main():
    """Main verification routine."""
    print("=" * 80)
    print("TranslateProject - Optional Dependencies Verification")
    print("=" * 80)
    print(f"Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Python: {sys.version.split()[0]}")
    print(f"Pip: ", end="")
    
    # Get pip version
    try:
        pip_version = subprocess.run(
            [sys.executable, "-m", "pip", "--version"],
            capture_output=True,
            text=True,
            timeout=5
        )
        print(pip_version.stdout.strip())
    except Exception:
        print("unknown")
    
    print("\n" + "-" * 80)
    print("Verifying package names on PyPI...")
    print("-" * 80 + "\n")
    
    results: Dict[str, Tuple[bool, str, str]] = {}
    
    for package_name, description in OPTIONAL_DEPS.items():
        print(f"Checking: {package_name:20s} ... ", end="", flush=True)
        success, message = verify_package(package_name)
        results[package_name] = (success, message, description)
        print(message)
    
    # Summary
    print("\n" + "=" * 80)
    print("SUMMARY")
    print("=" * 80)
    
    verified = sum(1 for success, _, _ in results.values() if success)
    total = len(results)
    
    print(f"\nVerified: {verified}/{total} packages")
    
    if verified < total:
        print("\nFailed packages:")
        for package_name, (success, message, description) in results.items():
            if not success:
                print(f"  - {package_name}: {message}")
                print(f"    Description: {description}")
    
    print("\n" + "-" * 80)
    print("NOTES:")
    print("-" * 80)
    print("1. Failed verifications may indicate:")
    print("   - Incorrect package name (check PyPI: https://pypi.org)")
    print("   - Network connectivity issues")
    print("   - Package not yet published")
    print("\n2. Update requirements-optional.txt with correct names")
    print("\n3. Document verification status in docs/DEPENDENCIES.md")
    print("\n4. This script does NOT install packages (verification only)")
    print("=" * 80)
    
    # Always exit 0 (don't break scaffold)
    return 0


if __name__ == "__main__":
    sys.exit(main())
