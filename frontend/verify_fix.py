#!/usr/bin/env python3
"""Verify the three preview-note fixes in MelodyEditor.jsx."""

with open("./melodia/frontend/src/components/MelodyEditor.jsx") as f:
    content = f.read()

checks = [
    ("handleCellMouseEnter filters previews", 
     "...prevNotes.filter(n => !n.isPreview)" in content and "isPreview: true" in content),
    ("handleMouseUp filters previews", 
     content.count("...prevNotes.filter(n => !n.isPreview)") >= 2),
    ("handlePlay filters preview notes", 
     "const realNotes = notes.filter(n => !n.isPreview)" in content),
]

all_pass = True
for label, result in checks:
    status = "✓" if result else "✗"
    print(f"{status} {label}")
    if not result:
        all_pass = False

if all_pass:
    print("\nAll fixes verified.")
else:
    print("\nSome checks failed.")
