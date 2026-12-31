from pathlib import Path
from django.conf import settings
from django.http import FileResponse, Http404, HttpResponse

def guide(request, lang, format):
    if lang not in ("fa","en") or format not in ("html","txt","pdf"):
        raise Http404
    path = Path(settings.BASE_DIR) / "docs" / "bilingual" / f"DMS-Guide-{lang}.{format}"
    if not path.is_file():
        raise Http404
    if format == "html":
        return HttpResponse(path.read_text(encoding="utf-8"), content_type="text/html; charset=utf-8")
    return FileResponse(path.open("rb"), content_type="application/pdf" if format=="pdf" else "text/plain; charset=utf-8",
                        as_attachment=True, filename=path.name)
