from .localization import tr_lazy
from django.shortcuts import render, get_object_or_404, redirect
from django.http import FileResponse
from django.core.files.storage import default_storage
from django import forms
from .models import FiscalYear, Branch, Account, Detail, Attachment, DocumentEvent, Journal, FinancialDocument, FiscalPeriod
from .reports import ledger, trial
from .corrections import register_correction
from .attachments import add_attachment
from .forms import JournalForm

class ReportFilter(forms.Form):
    year = forms.ModelChoiceField(label=tr_lazy("سال مالی"), queryset=FiscalYear.objects.all())
    branch = forms.ModelChoiceField(label=tr_lazy("شعبه"), queryset=Branch.objects.all(), required=False)
    account = forms.ModelChoiceField(label=tr_lazy("حساب"), queryset=Account.objects.all(), required=False)
    detail = forms.ModelChoiceField(label=tr_lazy("تفصیلی"), queryset=Detail.objects.all(), required=False)

def financial_report(request):
    form = ReportFilter(request.GET or None)
    rows = []
    mode = request.GET.get("mode", "trial")
    if form.is_valid():
        d = form.cleaned_data
        if mode == "ledger":
            rows = ledger(year=d["year"], branch=d["branch"], account=d["account"], detail=d["detail"])
        else:
            mode = "trial"
            rows = trial(year=d["year"], branch=d["branch"])
    return render(request, "accounting/report.html", {"form":form,"rows":rows,"mode":mode})

def history_context(kind, pk):
    return {"events":DocumentEvent.objects.filter(object_type=kind, object_id=pk).order_by("occurred_at","pk"),
            "attachments":Attachment.objects.filter(object_type=kind, object_id=pk).order_by("-created_at"),
            "object_kind":kind, "object_pk":pk}

def attachment_add(request, kind, pk):
    if request.method == "POST":
        upload = request.FILES.get("file")
        if not upload:
            return render(request, "accounting/error.html", {"message":tr_lazy("فایل انتخاب نشده است")}, status=400)
        try:
            add_attachment(object_type=kind, object_id=pk, upload=upload, actor="local-preview")
        except (ValueError, Journal.DoesNotExist, FinancialDocument.DoesNotExist) as exc:
            return render(request, "accounting/error.html", {"message":str(exc)}, status=400)
    if kind == "journal":
        return redirect("accounting:journal_detail", pk=pk)
    return redirect("accounting:operation_detail", pk=pk)

def attachment_download(request, pk):
    attachment = get_object_or_404(Attachment, pk=pk)
    return FileResponse(default_storage.open(attachment.file_reference, "rb"),
                        as_attachment=True, filename=attachment.original_name)

def correction_create(request, pk):
    original = get_object_or_404(Journal, pk=pk)
    form = JournalForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        try:
            journal = register_correction(original_id=pk, year=d["year"], period=d["period"],
                date=d["date"], actor="local-preview", reason=d["description"],
                lines=[dict(account=d["debit_account"], debit=d["amount"], credit=0),
                       dict(account=d["credit_account"], debit=0, credit=d["amount"])])
            return redirect("accounting:journal_detail", pk=journal.pk)
        except ValueError as exc:
            form.add_error(None, str(exc))
    return render(request, "accounting/form.html", {"form":form, "title":tr_lazy("اصلاح مابه‌التفاوت"), "original":original})

def financial_statements(request):
    from .financial_statements import statements
    form = ReportFilter(request.GET or None)
    result = None
    if form.is_valid():
        result = statements(year=form.cleaned_data["year"], branch=form.cleaned_data["branch"])
    return render(request, "accounting/statements.html", {"form":form,"result":result})
