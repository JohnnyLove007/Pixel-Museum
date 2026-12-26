"""Check PT-BR catalog source binding and formatting regressions."""
import gzip
import hashlib
import json
import re
import runpy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIELDS = ("title", "subtitle", "summary", "body", "story_headings")
NAMED_KINDS = {"game", "console", "computer", "hardware", "organization", "person", "publication", "event"}

def read(path):
    return json.loads(path.read_text(encoding="utf-8"))

def main():
    registry = read(ROOT / "source-data.json")
    row = next(x for x in registry["compressed_files"] if x["path"] == "content/catalog.json")
    raw = gzip.decompress((ROOT / row["archive"]).read_bytes())
    assert len(raw) == row["bytes"] and hashlib.sha256(raw).hexdigest() == row["sha256"]
    catalogs = [json.loads(raw), read(ROOT / "content/human-history.json")]
    source = {}
    for c in catalogs:
        for e in c["entries"]:
            for n, owner in enumerate([e, *e.get("editorial_features", [])]):
                assert owner["id"] not in source
                source[owner["id"]] = (owner, n > 0, owner.get("kind", e.get("kind", "")))
    doc = read(ROOT / "content/museum-locales/pt.json")
    projection = runpy.run_path(str(ROOT / "tools/project-reviewed-locales.py"))
    runtime, audit = projection["project"](doc, catalogs, "pt")
    assert not audit["stale"] and not audit["not_in_package"]
    assert set(runtime["entries"]) == set(source)
    checked = awards = multiline = paragraphs = 0
    for key, (owner, feature, kind) in source.items():
        dst = runtime["entries"][key]
        src = projection["source_fields"](owner)
        if not feature and kind in NAMED_KINDS:
            assert dst["title"] == src["title"], (key, "official title")
        for f in FIELDS:
            s, d = src[f], dst[f]
            assert type(s) is type(d), (key, f)
            aa = s if isinstance(s, list) else [s]
            bb = d if isinstance(d, list) else [d]
            assert len(aa) == len(bb), (key, f, "array length")
            if f == "body":
                paragraphs += len(aa)
            for i, (a, b) in enumerate(zip(aa, bb)):
                assert not a.strip() or b.strip(), (key, f, i, "missing text")
                assert re.findall(r"\n+", a) == re.findall(r"\n+", b), (key, f, i, "line breaks")
                assert not (set(re.findall(r"(?<!\d)(?:1[4-9]\d{2}|20\d{2})(?!\d)", a)) - set(re.findall(r"(?<!\d)(?:1[4-9]\d{2}|20\d{2})(?!\d)", b))), (key, f, i, "missing year")
                if "\n" in a:
                    multiline += 1
                assert not re.search(r"(?<=\w)-[ \t]+(?=\w)", b), (key, f, i, "stray hyphen whitespace")
                blocks = a.split("\n\n")
                if (f == "body" and key.startswith(("the-game-awards-", "golden-joystick-awards-"))
                    and len(blocks) >= 8 and all("\n" in block for block in blocks)):
                    translated = b.split("\n\n")
                    assert len(translated) == len(blocks), (key, i, "awards list")
                    for original, localized in zip(blocks, translated):
                        assert original.split("\n", 1)[1] == localized.split("\n", 1)[1], (key, i, "award winner/name")
                        assert localized.split("\n", 1)[0].strip(), (key, i, "award category")
                    awards += 1
                checked += 1
    print(f"PT-BR catalog: {len(source)} records, {paragraphs} paragraphs, {checked} text slots, "
          f"{multiline} multiline slots, {awards} lists validated.")

if __name__ == "__main__":
    main()
