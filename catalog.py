
#!/usr/bin/env python3
import re
from pathlib import Path

ROOT = Path(".")
EXTENSIONS = {".hpp", ".cpp", ".h", ".cc"}

PATTERNS = {
    "Blocks / Items / Tools": r"enum\s+(?:class\s+)?(?:Block|CraftItem|ToolType|ItemType)\b",
    "Other enums": r"enum\s+(?:class\s+)?\w+",
}

def extract_enum(text, start):
    brace = text.find("{", start)
    if brace == -1:
        return None

    depth = 0
    for i in range(brace, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return text[start:i + 1]
    return None

def main():
    files = [
        p for p in ROOT.rglob("*")
        if p.is_file() and p.suffix in EXTENSIONS
        and ".git" not in p.parts
    ]

    for category, pattern in PATTERNS.items():
        print(f"\n{'=' * 60}")
        print(category)
        print("=" * 60)

        for file in files:
            try:
                text = file.read_text(errors="ignore")
            except Exception:
                continue

            for match in re.finditer(pattern, text):
                block = extract_enum(text, match.start())
                if not block:
                    continue

                line = text.count("\n", 0, match.start()) + 1

                print(f"\n📁 {file} | Line {line}")
                print(block)

if __name__ == "__main__":
    main()
