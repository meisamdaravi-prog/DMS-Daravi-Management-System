from django.db.models import Sum
from django.shortcuts import get_object_or_404, render
from .models import Journal, JournalLine, FinancialDocument, FiscalYear
from .services import official_lines
from .report_views import history_context
from identity.access import request_active_branch


def dashboard(request):
    year = FiscalYear.objects.order_by("-starts_on").first()
    branch = request_active_branch(request)
    journals = Journal.objects.select_related("branch", "year")
    if branch is not None:
        journals = journals.filter(branch=branch)
    if year:
        journals = journals.filter(year=year)
    return render(request, "accounting/dashboard.html", {
        "year": year,
        "recent": journals.order_by("-registered_at")[:10],
        "pending": journals.filter(status="registered").count(),
        "approved": journals.filter(status__in=["approved", "final"]).count(),
        "operations": (FinancialDocument.objects.filter(branch=branch).count() if branch is not None else FinancialDocument.objects.count()),
    })


def journal_list(request):
    branch = request_active_branch(request)
    rows = Journal.objects.select_related("year", "branch")
    if branch is not None:
        rows = rows.filter(branch=branch)
    rows = rows.order_by("-financial_date", "-number")
    return render(request, "accounting/journals.html", {"rows": rows})


def journal_detail(request, pk):
    journal = get_object_or_404(Journal.objects.select_related("year", "branch", "source"), pk=pk)
    lines = journal.lines.select_related("account", "detail")
    totals = lines.aggregate(debit=Sum("debit"), credit=Sum("credit"))
    return render(request, "accounting/journal_detail.html", {"journal": journal, "lines": lines, "totals": totals, **history_context("journal", journal.pk)})


def trial_balance(request):
    year = get_object_or_404(FiscalYear, pk=request.GET["year"]) if request.GET.get("year", "").isdigit() else FiscalYear.objects.order_by("-starts_on").first()
    branch = request_active_branch(request)
    lines = official_lines()
    if branch is not None:
        lines = lines.filter(journal__branch=branch)
    if year:
        lines = lines.filter(journal__year=year)
    else:
        lines = lines.none()
    rows = lines.values("account__code", "account__name").annotate(debit=Sum("debit"), credit=Sum("credit")).order_by("account__code")
    return render(request, "accounting/trial_balance.html", {"year": year, "rows": rows, "years": FiscalYear.objects.order_by("-starts_on")})


def operations(request):
    branch = request_active_branch(request)
    rows = FinancialDocument.objects.select_related("party", "branch", "year")
    if branch is not None:
        rows = rows.filter(branch=branch)
    rows = rows.order_by("-registered_at")
    return render(request, "accounting/operations.html", {"rows": rows})


def operation_detail(request, pk):
    doc = get_object_or_404(FinancialDocument, pk=pk)
    return render(request, "accounting/operation_detail.html", {"doc": doc, "journals": doc.journals.all(), "items": doc.items.select_related("item"), **history_context(doc.kind, doc.pk)})
