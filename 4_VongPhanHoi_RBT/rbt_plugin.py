"""Optional pytest adapter, one test function named test_tc03_* for each ID."""
import re
from pathlib import Path
import json
import pytest

def pytest_collection_modifyitems(config,items):
    selected=json.loads(Path("selection.json").read_text(encoding="utf8"))["ids"]
    if not selected or len(set(selected))!=len(selected):
        raise pytest.UsageError("Empty or duplicate selection")
    found={}
    skipped=[]
    for item in items:
        match=re.match(r"^test_tc_?(\d\d)(?:_|$)",item.name,re.I)
        key="TC-"+match[1] if match else None
        if key not in selected:
            skipped.append(item)
        elif key in found:
            raise pytest.UsageError("Ambiguous test mapping: "+key)
        else:
            found[key]=item
    missing=set(selected)-set(found)
    if missing:
        raise pytest.UsageError("Missing tests: "+str(sorted(missing)))
    if skipped:
        config.hook.pytest_deselected(items=skipped)
    items[:]=[found[k] for k in selected]

