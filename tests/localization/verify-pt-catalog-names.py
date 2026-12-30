"""Regression cases for PT-BR proper names and accidental repetitions."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIELDS = ("title", "subtitle", "summary", "body", "story_headings")

def normalize(text):
    return text.replace("’", "'").replace("–", "-").replace("—", "-")

def main():
    entries = json.loads((ROOT / "content/museum-locales/pt.json").read_text(encoding="utf-8"))["entries"]
    cases = json.loads(Path(__file__).with_name("pt-proper-name-cases.json").read_text(encoding="utf-8"))
    for identity, field, index, name in cases:
        value = entries[identity][field]
        text = value[index] if isinstance(value, list) else value
        assert re.search(r"(?<!\w)" + re.escape(normalize(name)) + r"(?!\w)", normalize(text), re.I), (identity, field, index, name)
    bad = re.compile(r"\b(como|cantores|campeão|arcade|visual|PlayStation|Nintendo|Randy|monomotor)\s+\1\b", re.I)
    for identity, entry in entries.items():
        for field in FIELDS:
            value = entry[field]
            for text in value if isinstance(value, list) else [value]:
                assert not bad.search(text), (identity, field, "accidental repeated word")
    assert "analógico direito" in entries["workbook-04-15-skate-3"]["summary"]
    assert "tabuleiro" not in entries["workbook-04-15-skate-3"]["summary"]
    assert "Ready at Dawn" in entries["daxter-2006"]["body"][0]
    print(f"Validated {len(cases)} proper-name occurrences and repeated-word regressions.")

if __name__ == "__main__":
    main()
