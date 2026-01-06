"""Run test and write output to file."""
import subprocess
import sys

result = subprocess.run(
    [sys.executable, "-m", "pytest", "tests/test_pdf/test_pdf_strategies.py", "-v", "--tb=short"],
    capture_output=True,
    text=True
)

with open("test_output.txt", "w") as f:
    f.write("STDOUT:\n")
    f.write(result.stdout)
    f.write("\n\nSTDERR:\n")
    f.write(result.stderr)
    f.write(f"\n\nReturn code: {result.returncode}")

print("Output written to test_output.txt")
