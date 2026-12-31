from .localization import tr_lazy
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_POST
from .forms import OperationForm, JournalForm
from .operations import register_operation
from .services import register_journal, transition_journal
from .models import Journal, Branch
from identity.access import request_active_branch, actor_reference_for_user

def operation_create(request):
    form = OperationForm(request.POST if request.method == "POST" else None)
    branch = request_active_branch(request)
    if branch is not None:
        form.fields["branch"].queryset = Branch.objects.filter(pk=branch.pk)
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        mapping = {k:d[k] for k in ("receivable","payable","sales","purchases","input_tax","output_tax") if d.get(k)}
        items = []
        if d["kind"] in ("sale","purchase"):
            items = [dict(item=d["item"], quantity=d["quantity"], unit_price=d["unit_price"],
                          discount=d.get("discount") or 0, tax=d.get("tax") or 0)]
        try:
            doc = register_operation(kind=d["kind"], branch=d["branch"], year=d["year"], period=d["period"],
                date=d["date"], actor=actor_reference_for_user(request.user), party=d.get("party"), items=items,
                amount=d.get("amount") or 0, settlement_account=d.get("settlement_account"),
                expense_account=d.get("expense_account"), mapping=mapping, description=d.get("description",""))
            return redirect("accounting:operation_detail", pk=doc.pk)
        except (ValueError, KeyError) as exc:
            form.add_error(None, str(exc))
    return render(request, "accounting/form.html", {"form":form,"title":tr_lazy("ثبت عملیات مالی")})

def journal_create(request):
    form = JournalForm(request.POST if request.method == "POST" else None)
    branch = request_active_branch(request)
    if branch is not None:
        form.fields["branch"].queryset = Branch.objects.filter(pk=branch.pk)
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        try:
            journal = register_journal(year=d["year"], period=d["period"], branch=d["branch"], date=d["date"],
                actor=actor_reference_for_user(request.user), description=d.get("description",""),
                lines=[dict(account=d["debit_account"], debit=d["amount"], credit=0),
                       dict(account=d["credit_account"], debit=0, credit=d["amount"])])
            return redirect("accounting:journal_detail", pk=journal.pk)
        except ValueError as exc:
            form.add_error(None, str(exc))
    return render(request, "accounting/form.html", {"form":form,"title":tr_lazy("ثبت سند دستی")})

@require_POST
def journal_transition(request, pk):
    journal = get_object_or_404(Journal, pk=pk)
    try:
        transition_journal(journal.pk, request.POST.get("target"), actor_reference_for_user(request.user))
    except ValueError as exc:
        return render(request, "accounting/error.html", {"message":str(exc)}, status=400)
    return redirect("accounting:journal_detail", pk=pk)
