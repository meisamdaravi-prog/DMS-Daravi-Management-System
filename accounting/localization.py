import json
from pathlib import Path
from django.utils.functional import lazy
from django.utils.translation import get_language

EN = json.loads(Path(__file__).with_name("translations_en.json").read_text(encoding="utf-8"))

def tr(text):
    return EN.get(str(text), str(text)) if (get_language() or "fa").startswith("en") else str(text)

tr_lazy = lazy(tr, str)
