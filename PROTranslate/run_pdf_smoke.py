"""Run PDF smoke tests and write results to file."""
import subprocess
import sys

result = subprocess.run(
    [sys.executable, "-m", "pytest", "tests/test_pdf/test_pdf_smoke_and_integration.py", "-v", "--tb=short"],
    capture_output=True,
    text=True
)

with open("smoke_test_output.txt", "w") as f:
    f.write("STDOUT:\n")
    f.write(result.stdout)
    f.write("\n\nSTDERR:\n")
    f.write(result.stderr)
    f.write(f"\n\nReturn code: {result.returncode}\n")

print(f"Smoke test results written to smoke_test_output.txt, return code: {result.returncode}")
