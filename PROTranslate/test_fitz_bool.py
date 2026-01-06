"""Test fitz document boolean evaluation."""
import fitz

doc = fitz.open()
print(f"Empty doc: {doc}")
print(f"len(doc): {len(doc)}")
print(f"bool(doc): {bool(doc)}")
print(f"not doc: {not doc}")
print(f"doc is None: {doc is None}")

if not doc:
    print("'if not doc' is True - this is the bug!")
else:
    print("'if not doc' is False - not the bug")

if doc is None:
    print("'if doc is None' is True")
else:
    print("'if doc is None' is False")
