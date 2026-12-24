"""Validate complete PT UI key coverage and C++ formatting/controller tokens."""
import json
from pathlib import Path
import re

root = Path(__file__).resolve().parents[2]
source = json.loads((root / "content/ui-locales/en.json").read_text(encoding="utf-8"))
target = json.loads((root / "content/ui-locales/pt.json").read_text(encoding="utf-8"))
assert source["schema_version"] == target["schema_version"]
assert target["locale"] == "pt"
formats = re.compile(r"%(?:%|[-+ #0.123456789]*\*?[hljztL]*[diuoxXfFeEgGaAcspn])")
controls = re.compile(r"\{(?:left_stick|right_stick|dpad|touchpad|cross|circle|square|triangle|l1|r1|l2|r2|options)\}")
for group in ("strings", "music_strings"):
    assert source[group].keys() == target[group].keys(), group
    for key, value in target[group].items():
        assert isinstance(value, str) and value.strip() and "\0" not in value, key
        assert len(key.encode("utf-8")) <= 2048 and len(value.encode("utf-8")) <= 8192, key
        assert formats.findall(key) == formats.findall(value), key
        assert controls.findall(key) == controls.findall(value), key
    print(f"{group}: {len(target[group])} keys; format and controls passed")
assert target["strings"]["Options"] == "Opções"
assert target["strings"]["Choose your language."] == "Escolha seu idioma."
