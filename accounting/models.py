from .localization import tr_lazy
from django.db import models
from django.db.models import Q


class Company(models.Model):
    singleton_key = models.PositiveSmallIntegerField(default=1, editable=False, unique=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(singleton_key=1),
                name="accounting_company_singleton_key_one",
            ),
        ]

    def __str__(self):
        return self.name

    name = models.CharField(max_length=200)
    address = models.TextField(blank=True)


class Branch(models.Model):
    def __str__(self):
        return self.name

    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    name = models.CharField(max_length=150)
    code = models.CharField(max_length=30)
    active = models.BooleanField(default=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["company", "code"], name="branch_code_unique")]


class FiscalYear(models.Model):
    def __str__(self):
        return self.name

    name = models.CharField(max_length=80, unique=True)
    starts_on = models.DateField()
    ends_on = models.DateField()
    closed = models.BooleanField(default=False)


class FiscalPeriod(models.Model):
    def __str__(self):
        return self.name

    year = models.ForeignKey(FiscalYear, on_delete=models.PROTECT)
    name = models.CharField(max_length=80)
    starts_on = models.DateField()
    ends_on = models.DateField()
    closed = models.BooleanField(default=False)


class Account(models.Model):
    is_treasury = models.BooleanField(default=False)

    def __str__(self):
        return self.name

    CATEGORIES = [(x,x) for x in ("asset","liability","equity","revenue","expense","memorandum","unknown")]
    category = models.CharField(max_length=20, choices=CATEGORIES, default="unknown")

    # Levels 1–3 are group, general and subsidiary.
    code = models.CharField(max_length=40, unique=True)
    name = models.CharField(max_length=200)
    level = models.PositiveSmallIntegerField()
    parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.PROTECT)
    active = models.BooleanField(default=True)


class Detail(models.Model):
    def __str__(self):
        return self.name

    code = models.CharField(max_length=40, unique=True, editable=False)
    name = models.CharField(max_length=200)
    active = models.BooleanField(default=True)
    accounts = models.ManyToManyField(Account, related_name="details")

    def save(self, *args, **kwargs):
        from django.db import transaction
        from .account_codes import allocate_detail_code
        with transaction.atomic():
            if self._state.adding and not self.code:
                self.code = allocate_detail_code()
            super().save(*args, **kwargs)


class Party(models.Model):
    def __str__(self):
        return self.name

    code = models.CharField(max_length=40, unique=True)
    name = models.CharField(max_length=200)
    detail = models.OneToOneField(Detail, null=True, blank=True, on_delete=models.PROTECT)
    active = models.BooleanField(default=True)

    def save(self, *args, **kwargs):
        from django.db import transaction
        with transaction.atomic():
            if self._state.adding and not self.detail_id:
                self.detail = Detail.objects.create(name=self.name)
            super().save(*args, **kwargs)


class Unit(models.Model):
    def __str__(self):
        return self.name

    name = models.CharField(max_length=80, unique=True)
    active = models.BooleanField(default=True)


class Item(models.Model):
    def __str__(self):
        return self.name

    code = models.CharField(max_length=40, unique=True)
    name = models.CharField(max_length=200)
    unit = models.ForeignKey(Unit, on_delete=models.PROTECT)
    active = models.BooleanField(default=True)


class Warehouse(models.Model):
    def __str__(self):
        return self.name

    branch = models.ForeignKey(Branch, on_delete=models.PROTECT)
    name = models.CharField(max_length=150)
    active = models.BooleanField(default=True)


class NumberCounter(models.Model):
    # Empty scope denotes a counter shared across all fiscal years.
    kind = models.CharField(max_length=32)
    scope = models.CharField(max_length=64, default="")
    last_number = models.PositiveBigIntegerField(default=0)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["kind", "scope"], name="number_counter_unique")]


class FinancialDocument(models.Model):
    header_discount = models.DecimalField(max_digits=22, decimal_places=0, default=0)

    KINDS = [(v, v) for v in ("sale", "purchase", "receipt", "payment", "expense")]
    kind = models.CharField(max_length=20, choices=KINDS)
    number = models.PositiveBigIntegerField(null=True, blank=True)
    branch = models.ForeignKey(Branch, on_delete=models.PROTECT)
    year = models.ForeignKey(FiscalYear, on_delete=models.PROTECT)
    financial_date = models.DateField()
    party = models.ForeignKey(Party, null=True, blank=True, on_delete=models.PROTECT)
    description = models.TextField(blank=True)
    status = models.CharField(max_length=20, default="draft")
    total = models.DecimalField(max_digits=22, decimal_places=0, default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    registered_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["kind", "number"], name="operation_number_unique")]


class Journal(models.Model):
    ENTRY_KINDS = [(v,v) for v in ("normal","opening","correction")]
    entry_kind = models.CharField(max_length=20, choices=ENTRY_KINDS, default="normal")

    STATUSES = [(v, v) for v in ("draft", "registered", "approved", "final", "void")]
    year = models.ForeignKey(FiscalYear, on_delete=models.PROTECT)
    period = models.ForeignKey(FiscalPeriod, on_delete=models.PROTECT)
    branch = models.ForeignKey(Branch, on_delete=models.PROTECT)
    number = models.PositiveBigIntegerField(null=True, blank=True)
    financial_date = models.DateField()
    description = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=STATUSES, default="draft")
    source = models.ForeignKey(FinancialDocument, null=True, blank=True, on_delete=models.PROTECT, related_name="journals")
    correction_of = models.ForeignKey("self", null=True, blank=True, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)
    registered_at = models.DateTimeField(null=True, blank=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    final_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["year", "number"], name="journal_year_number_unique"),
            models.UniqueConstraint(fields=["year","branch"], condition=Q(entry_kind="opening") & ~Q(status="void"), name="one_live_opening_per_branch_year")
        ]


class JournalLine(models.Model):
    @property
    def display_code(self):
        from .account_codes import combined_code
        return combined_code(self.account.code, self.detail.code if self.detail_id else None)

    journal = models.ForeignKey(Journal, on_delete=models.PROTECT, related_name="lines")
    account = models.ForeignKey(Account, on_delete=models.PROTECT)
    detail = models.ForeignKey(Detail, null=True, blank=True, on_delete=models.PROTECT)
    description = models.TextField(blank=True)
    debit = models.DecimalField(max_digits=22, decimal_places=0, default=0)
    credit = models.DecimalField(max_digits=22, decimal_places=0, default=0)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=(Q(debit__gt=0, credit=0) | Q(credit__gt=0, debit=0)), name="journal_line_one_side")
        ]


class InvoiceLine(models.Model):
    header_discount = models.DecimalField(max_digits=22, decimal_places=0, default=0)
    tax_rate = models.DecimalField(max_digits=7, decimal_places=3, null=True, blank=True)

    document = models.ForeignKey(FinancialDocument, on_delete=models.PROTECT, related_name="items")
    item = models.ForeignKey(Item, on_delete=models.PROTECT)
    quantity = models.DecimalField(max_digits=20, decimal_places=4)
    unit_price = models.DecimalField(max_digits=22, decimal_places=0)
    discount = models.DecimalField(max_digits=22, decimal_places=0, default=0)
    tax = models.DecimalField(max_digits=22, decimal_places=0, default=0)


class Allocation(models.Model):
    payment = models.ForeignKey(FinancialDocument, on_delete=models.PROTECT, related_name="allocations")
    invoice = models.ForeignKey(FinancialDocument, on_delete=models.PROTECT, related_name="settlements")
    amount = models.DecimalField(max_digits=22, decimal_places=0)


class DocumentEvent(models.Model):
    # Actor reference is a stable identifier supplied by the calling application.
    object_type = models.CharField(max_length=40)
    object_id = models.PositiveBigIntegerField()
    action = models.CharField(max_length=50)
    actor_reference = models.CharField(max_length=120)
    occurred_at = models.DateTimeField(auto_now_add=True)
    details = models.JSONField(default=dict)


class Attachment(models.Model):
    object_type = models.CharField(max_length=40)
    object_id = models.PositiveBigIntegerField()
    year = models.ForeignKey(FiscalYear, on_delete=models.PROTECT)
    file_reference = models.CharField(max_length=500)
    original_name = models.CharField(max_length=255)
    media_type = models.CharField(max_length=80)
    created_at = models.DateTimeField(auto_now_add=True)
    actor_reference = models.CharField(max_length=120)
    supersedes = models.ForeignKey("self", null=True, blank=True, on_delete=models.PROTECT)

class PostingDefaults(models.Model):
    company=models.OneToOneField(Company,on_delete=models.PROTECT)
    receivable=models.ForeignKey(Account,null=True,blank=True,on_delete=models.PROTECT,related_name="+")
    payable=models.ForeignKey(Account,null=True,blank=True,on_delete=models.PROTECT,related_name="+")
    sales=models.ForeignKey(Account,null=True,blank=True,on_delete=models.PROTECT,related_name="+")
    purchases=models.ForeignKey(Account,null=True,blank=True,on_delete=models.PROTECT,related_name="+")
    input_tax=models.ForeignKey(Account,null=True,blank=True,on_delete=models.PROTECT,related_name="+")
    output_tax=models.ForeignKey(Account,null=True,blank=True,on_delete=models.PROTECT,related_name="+")
    expense=models.ForeignKey(Account,null=True,blank=True,on_delete=models.PROTECT,related_name="+")

class AppearancePreference(models.Model):
    THEMES=[("cream",tr_lazy("کرم")),("carbon",tr_lazy("آبی کاربنی")),("gray",tr_lazy("خاکستری")),("glass",tr_lazy("مات شیشه‌ای")),("emerald",tr_lazy("سبز زمردی")),("gold",tr_lazy("سرمه‌ای و طلایی")),("ice",tr_lazy("سفید یخی"))]
    actor_reference=models.CharField(max_length=120,unique=True)
    theme=models.CharField(max_length=20,choices=THEMES,default="cream")
    font_size=models.CharField(max_length=10,choices=[("small",tr_lazy("کوچک")),("normal",tr_lazy("معمولی")),("large",tr_lazy("بزرگ"))],default="normal")
    density=models.CharField(max_length=10,choices=[("normal",tr_lazy("معمولی")),("compact",tr_lazy("فشرده"))],default="normal")


class EditingPreference(models.Model):
    actor_reference = models.CharField(max_length=120, unique=True)
    days = models.PositiveSmallIntegerField(default=3)

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(days__gte=0,days__lte=45),name="editing_days_range")]
