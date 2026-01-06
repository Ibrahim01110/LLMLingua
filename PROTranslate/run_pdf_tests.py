"""Run PPTX tests and write results to file."""
import subprocess
import sys

# Run PPTX tests
result = subprocess.run(
    [sys.executable, "-m", "pytest", "tests/test_pptx/", "-v", "--tb=short"],
    capture_output=True,
    text=True
)

with open("test_output.txt", "w") as f:
    f.write("STDOUT:\n")
    f.write(result.stdout)
    f.write("\n\nSTDERR:\n")
    f.write(result.stderr)
    f.write(f"\n\nReturn code: {result.returncode}\n")

print(f"Test results written to test_output.txt, return code: {result.returncode}")
