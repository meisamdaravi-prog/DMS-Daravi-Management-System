from .localization import tr_lazy
from django import forms
from .calendar import JalaliDateField
from .models import Branch, FiscalYear, FiscalPeriod, Party, Item, Account

class OperationForm(forms.Form):
    kind = forms.ChoiceField(label=tr_lazy("نوع عملیات"), choices=[("sale",tr_lazy("فروش")),("purchase",tr_lazy("خرید")),("receipt",tr_lazy("دریافت")),("payment",tr_lazy("پرداخت")),("expense",tr_lazy("هزینه"))])
    branch = forms.ModelChoiceField(label=tr_lazy("شعبه"), queryset=Branch.objects.filter(active=True))
    year = forms.ModelChoiceField(label=tr_lazy("سال مالی"), queryset=FiscalYear.objects.filter(closed=False))
    period = forms.ModelChoiceField(label=tr_lazy("دوره"), queryset=FiscalPeriod.objects.filter(closed=False))
    date = JalaliDateField(label=tr_lazy("تاریخ مالی شمسی"))
    party = forms.ModelChoiceField(label=tr_lazy("طرف حساب"), queryset=Party.objects.filter(active=True), required=False)
    item = forms.ModelChoiceField(label=tr_lazy("کالا"), queryset=Item.objects.filter(active=True), required=False)
    quantity = forms.DecimalField(label=tr_lazy("تعداد"), min_value=0.0001, decimal_places=4, required=False)
    unit_price = forms.DecimalField(label=tr_lazy("قیمت واحد"), min_value=0, decimal_places=0, required=False)
    discount = forms.DecimalField(label=tr_lazy("تخفیف ردیف"), min_value=0, decimal_places=0, required=False)
    tax = forms.DecimalField(label=tr_lazy("مالیات ردیف"), min_value=0, decimal_places=0, required=False)
    amount = forms.DecimalField(label=tr_lazy("مبلغ دریافت، پرداخت یا هزینه"), min_value=0, decimal_places=0, required=False)
    description = forms.CharField(label=tr_lazy("شرح"), required=False)
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for key, label in [("receivable",tr_lazy("حساب دریافتنی")),("payable",tr_lazy("حساب پرداختنی")),
                           ("sales",tr_lazy("حساب فروش")),("purchases",tr_lazy("حساب خرید")),
                           ("input_tax",tr_lazy("مالیات خرید")),("output_tax",tr_lazy("مالیات فروش")),
                           ("settlement_account",tr_lazy("حساب صندوق یا بانک")),("expense_account",tr_lazy("حساب هزینه"))]:
            self.fields[key] = forms.ModelChoiceField(label=label, queryset=Account.objects.filter(level=3, active=True), required=False)
        from .posting_defaults import defaults_for
        for key,account in defaults_for().items():
            field="expense_account" if key=="expense" else key
            if field in self.fields: self.initial.setdefault(field,account.pk)

    def clean(self):
        data = super().clean()
        kind = data.get("kind")
        required = {"sale":["item","quantity","unit_price","receivable","sales"],
                    "purchase":["item","quantity","unit_price","payable","purchases"],
                    "receipt":["party","amount","settlement_account","receivable"],
                    "payment":["party","amount","settlement_account","payable"],
                    "expense":["amount","expense_account","payable"]}.get(kind, [])
        if kind in ("sale","purchase") and data.get("tax"):
            required = required + (["output_tax"] if kind == "sale" else ["input_tax"])
        for key in required:
            if data.get(key) is None:
                self.add_error(key, tr_lazy("این فیلد لازم است."))
        if data.get("year") and data.get("period") and data["period"].year_id != data["year"].pk:
            self.add_error("period", tr_lazy("دوره متعلق به سال انتخابی نیست."))
        return data

class JournalForm(forms.Form):
    branch = forms.ModelChoiceField(label=tr_lazy("شعبه"), queryset=Branch.objects.filter(active=True))
    year = forms.ModelChoiceField(label=tr_lazy("سال مالی"), queryset=FiscalYear.objects.filter(closed=False))
    period = forms.ModelChoiceField(label=tr_lazy("دوره"), queryset=FiscalPeriod.objects.filter(closed=False))
    date = JalaliDateField(label=tr_lazy("تاریخ مالی شمسی"))
    debit_account = forms.ModelChoiceField(label=tr_lazy("حساب بدهکار"), queryset=Account.objects.filter(level=3,active=True))
    credit_account = forms.ModelChoiceField(label=tr_lazy("حساب بستانکار"), queryset=Account.objects.filter(level=3,active=True))
    amount = forms.DecimalField(label=tr_lazy("مبلغ ریال"), min_value=1, decimal_places=0)
    description = forms.CharField(label=tr_lazy("شرح"), required=False)
