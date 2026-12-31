from .localization import tr_lazy
from pathlib import Path
from uuid import uuid4
from django.core.files.storage import default_storage
from django.db import transaction
from .models import Attachment, DocumentEvent, Journal, FinancialDocument, FiscalYear

@transaction.atomic
def add_attachment(*, object_type, object_id, upload, actor, supersedes=None):
    objects = {"journal":Journal, "sale":FinancialDocument, "purchase":FinancialDocument,
               "receipt":FinancialDocument, "payment":FinancialDocument, "expense":FinancialDocument}
    if object_type not in objects:
        raise ValueError(tr_lazy("نوع سند نامعتبر است"))
    obj = objects[object_type].objects.get(pk=object_id)
    if isinstance(obj, FinancialDocument) and obj.kind != object_type:
        raise ValueError(tr_lazy("نوع سند با پیوست تطابق ندارد"))
    year = FiscalYear.objects.select_for_update().get(pk=obj.year_id)
    if year.closed:
        raise ValueError(tr_lazy("سال مالی بسته است"))
    suffix = Path(upload.name).suffix.lower()
    if suffix not in (".pdf",".jpg",".jpeg"):
        raise ValueError(tr_lazy("فقط PDF و JPG پذیرفته می‌شود"))
    if supersedes and (supersedes.object_type != object_type or supersedes.object_id != object_id):
        raise ValueError(tr_lazy("نسخه قبلی متعلق به این سند نیست"))
    reference = private_file_storage().save(f"documents/{year.pk}/{uuid4().hex}{suffix}", upload)
    attachment = Attachment.objects.create(object_type=object_type, object_id=object_id,
        year=year, file_reference=reference, original_name=Path(upload.name).name,
        media_type="application/pdf" if suffix == ".pdf" else "image/jpeg",
        actor_reference=actor, supersedes=supersedes)
    DocumentEvent.objects.create(object_type=object_type, object_id=object_id,
        action="attachment_added", actor_reference=actor, details={"attachment_id":attachment.pk})
    return attachment
