"""Prepare source-bound Brazilian Portuguese reuse candidates, never publish them.

Run tools/restore-source-data.py first. Review the resulting candidates against
their current museum contexts before promoting them to content/museum-locales.
Legacy Playhub descriptions are not interchangeable with rewritten exhibits.
"""
from pathlib import Path
import json
import runpy

ROOT = Path(__file__).resolve().parents[1]


def candidates(english, portuguese, catalogs, source_fields, source_hash):
    assert english["locale"] == "en" and portuguese["locale"] == "pt"
    owners = {}
    for catalog in catalogs:
        for entry in catalog["entries"]:
            for owner in (entry, *entry.get("editorial_features", [])):
                if owner["id"] in owners:
                    raise ValueError("Duplicate current owner: " + owner["id"])
                owners[owner["id"]] = owner
    result = {"schema_version": 2, "locale": "pt", "default_locale": "en",
              "source_language": "en", "publication_status": "review-required",
              "entries": {}}
    skipped = {"no_current_owner": 0, "no_exact_english": 0,
               "different_source": 0, "invalid_translation": 0}
    for identity, row in portuguese["entries"].items():
        current = owners.get(identity)
        legacy_en = english["entries"].get(identity)
        if current is None:
            skipped["no_current_owner"] += 1
            continue
        if legacy_en is None or source_fields(legacy_en) != source_fields(current):
            skipped["no_exact_english"] += 1
            continue
        before, after = legacy_en.get("provenance", {}), row.get("provenance", {})
        identity_fields = ("source_repository", "source_file", "source_record_id",
                           "source_sha256")
        if not all(before.get(field) and before[field] == after.get(field)
                   for field in identity_fields):
            skipped["different_source"] += 1
            continue
        values = {}
        valid = True
        for field, source in source_fields(current).items():
            if not source:
                continue
            translated = row.get(field)
            if isinstance(source, list):
                valid = (isinstance(translated, list) and len(translated) == len(source)
                         and all(isinstance(item, str) and item.strip() and "\0" not in item
                                 and len(item.encode("utf-8")) <= 65536 for item in translated))
            else:
                valid = (isinstance(translated, str) and translated.strip()
                         and "\0" not in translated and len(translated.encode("utf-8")) <= 16384)
            if not valid:
                break
            values[field] = translated
        if not valid or not values:
            skipped["invalid_translation"] += 1
            continue
        values["provenance"] = {
            "source_fields_sha256": source_hash(current),
            "mode": "Exact existing Playhub source match; editorial review required",
            "legacy_provenance": after,
        }
        result["entries"][identity] = values
    return result, skipped


def main():
    read = lambda path: json.loads((ROOT / path).read_text(encoding="utf-8"))
    projection = runpy.run_path(str(ROOT / "tools/project-reviewed-locales.py"))
    result, skipped = candidates(
        read("content/locales/en.json"), read("content/locales/pt.json"),
        [read("content/catalog.json"), read("content/human-history.json")],
        projection["source_fields"], projection["source_hash"],
    )
    target = ROOT / "build/pt-legacy-candidates.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(result['entries'])} exact-source candidates require editorial review; "
          f"skipped: {json.dumps(skipped, sort_keys=True)}")


if __name__ == "__main__":
    main()
