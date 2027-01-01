import hashlib
import json
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT / "scripts"))
from package import build


def test_native_archive_and_feed(tmp_path):
    if not (ROOT / "dist/index.js").is_file():
        pytest.skip("native bundle not built")
    schema = ROOT / "web/node_modules/@hanafubuki/extension-sdk/schemas/extension.schema.json"
    if not schema.is_file():
        pytest.skip("native SDK not installed")
    jsonschema=pytest.importorskip("jsonschema")
    archive=build(tmp_path)
    (entry,)=json.loads((tmp_path/"latest.json").read_text("utf-8"))
    with zipfile.ZipFile(archive) as bundle:
        names=set(bundle.namelist())
        assert {"extension.json","dist/index.js","dist/style.css","backend/main.py","backend/mc_launcher/descriptor.json","LICENSE","NOTICE"} <= names
        assert not any(n.startswith(("ui/","schemas/","web/","tests/","panels/","types/")) or "\\" in n or "__pycache__" in n for n in names)
        assert "hanafubuki-extension.toml" not in names
        manifest=json.loads(bundle.read("extension.json"))
        assert b"hanafubuki-extension==0.5.3" in bundle.read("requirements.txt")
        assert b"__hanafubukiRuntime" in bundle.read("dist/index.js")
    jsonschema.validate(manifest,json.loads(schema.read_text("utf-8")))
    assert manifest["engines"]["hanafubuki"]==">=0.5.3"
    assert entry["version"]==manifest["version"]
    assert entry["download_url"].endswith("/v"+entry["version"]+"/"+archive.name)
    assert entry["sha256"]==hashlib.sha256(archive.read_bytes()).hexdigest()
