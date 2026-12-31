from .localization import tr_lazy
from django.shortcuts import render, get_object_or_404, redirect
from django.http import FileResponse
from .private_storage import private_file_storage
from django import forms
from .models import FiscalYear, Branch, Account, Detail, Attachment, DocumentEvent, Journal, FinancialDocument, FiscalPeriod
from .reports import ledger, trial
from .corrections import register_correction
from .attachments import add_attachment
from .forms import JournalForm
from identity.access import request_active_branch, company_aggregate_report, actor_reference_for_user

class ReportFilter(forms.Form):
    year = forms.ModelChoiceField(label=tr_lazy("سال مالی"), queryset=FiscalYear.objects.all())
    branch = forms.ModelChoiceField(label=tr_lazy("شعبه"), queryset=Branch.objects.all(), required=False)
    account = forms.ModelChoiceField(label=tr_lazy("حساب"), queryset=Account.objects.all(), required=False)
    detail = forms.ModelChoiceField(label=tr_lazy("تفصیلی"), queryset=Detail.objects.all(), required=False)

def financial_report(request):
    form = ReportFilter(request.GET or None)
    branch = request_active_branch(request)
    if branch is not None:
        form.fields["branch"].queryset = Branch.objects.filter(pk=branch.pk)
    rows = []
    mode = request.GET.get("mode", "trial")
    if form.is_valid():
        d = form.cleaned_data
        if branch is not None:
            d["branch"] = branch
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
            add_attachment(object_type=kind, object_id=pk, upload=upload, actor=actor_reference_for_user(request.user))
        except (ValueError, Journal.DoesNotExist, FinancialDocument.DoesNotExist) as exc:
            return render(request, "accounting/error.html", {"message":str(exc)}, status=400)
    if kind == "journal":
        return redirect("accounting:journal_detail", pk=pk)
    return redirect("accounting:operation_detail", pk=pk)

def attachment_download(request, pk):
    attachment = get_object_or_404(Attachment, pk=pk)
    return FileResponse(private_file_storage().open(attachment.file_reference, "rb"),
                        as_attachment=True, filename=attachment.original_name)

def correction_create(request, pk):
    original = get_object_or_404(Journal, pk=pk)
    form = JournalForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        try:
            journal = register_correction(original_id=pk, year=d["year"], period=d["period"],
                date=d["date"], actor=actor_reference_for_user(request.user), reason=d["description"],
                lines=[dict(account=d["debit_account"], debit=d["amount"], credit=0),
                       dict(account=d["credit_account"], debit=0, credit=d["amount"])])
            return redirect("accounting:journal_detail", pk=journal.pk)
        except ValueError as exc:
            form.add_error(None, str(exc))
    return render(request, "accounting/form.html", {"form":form, "title":tr_lazy("اصلاح مابه‌التفاوت"), "original":original})

def financial_statements(request):
    from .financial_statements import statements
    form = ReportFilter(request.GET or None)
    branch = request_active_branch(request)
    if branch is not None:
        form.fields["branch"].queryset = Branch.objects.filter(pk=branch.pk)
    result = None
    if form.is_valid():
        result = statements(year=form.cleaned_data["year"], branch=branch or form.cleaned_data["branch"])
    return render(request, "accounting/statements.html", {"form":form,"result":result})

def company_aggregate(request):
    rows = company_aggregate_report(request.user, request.active_context.company)
    return render(request, "accounting/company_aggregate.html", {
        "company": request.active_context.company,
        "rows": rows,
    })
