from .localization import tr_lazy
"""Accounting rules for maintaining the chart of accounts."""
from django.core.exceptions import ValidationError
from django.db.models import Q
from .models import Account, Detail, JournalLine, Party, PostingDefaults
from .posting_defaults import FIELDS

def default_links(account):
    condition = Q()
    for field in FIELDS:
        condition |= Q(**{field: account})
    return PostingDefaults.objects.filter(condition).exists()

def account_dependencies(account):
    return {
        tr_lazy("زیرحساب"): Account.objects.filter(parent=account).exists(),
        "تفصیلی مرتبط": account.details.exists(),
        tr_lazy("ردیف سند"): JournalLine.objects.filter(account=account).exists(),
        tr_lazy("حساب پیش‌فرض عملیات"): default_links(account),
    }

def account_delete_reasons(account):
    return [label for label, exists in account_dependencies(account).items() if exists]

def validate_account_change(instance, data):
    level, parent = data.get("level"), data.get("parent")
    code = data.get("code") or ""
    if level not in (1, 2, 3) or (level == 1 and parent) or (level != 1 and (not parent or parent.level != level-1)):
        raise ValidationError(tr_lazy("ساختار گروه، کل و معین معتبر نیست."))
    if not code.isascii() or not code.isdigit() or len(code) != level or code.startswith("0"):
        raise ValidationError(tr_lazy("کد گروه، کل و معین باید به ترتیب یک، دو و سه رقم انگلیسی باشد."))
    if parent and (parent.pk == instance.pk or not code.startswith(parent.code)):
        raise ValidationError(tr_lazy("کد و والد حساب با ساختار درخت سازگار نیست."))
    if parent and data.get("category") != parent.category:
        raise ValidationError(tr_lazy("طبقه مالی باید با حساب والد یکسان باشد."))
    if data.get("is_treasury") and level != 3:
        raise ValidationError(tr_lazy("علامت خزانه فقط برای حساب معین مجاز است."))
    if data.get("active") and parent and not parent.active:
        raise ValidationError(tr_lazy("حساب والد غیرفعال است."))
    if not instance.pk:
        return
    old = Account.objects.get(pk=instance.pk)
    structural = (old.code,old.level,old.parent_id,old.category,old.is_treasury)
    new = (code,level,parent.pk if parent else None,data.get("category"),bool(data.get("is_treasury")))
    if structural != new and account_delete_reasons(old):
        raise ValidationError(tr_lazy("ساختار حساب دارای وابستگی قابل تغییر نیست."))
    if old.active and not data.get("active"):
        if Account.objects.filter(parent=old,active=True).exists():
            raise ValidationError(tr_lazy("ابتدا زیرحساب‌های فعال را تعیین تکلیف کنید."))
        if default_links(old):
            raise ValidationError(tr_lazy("ابتدا حساب پیش‌فرض عملیات را جایگزین کنید."))
        if JournalLine.objects.filter(account=old,journal__status__in=["registered","approved"]).exists():
            raise ValidationError(tr_lazy("حساب در سند ثبت‌شده یا تأییدشده غیرقطعی استفاده شده است."))

def validate_detail_change(instance, data):
    accounts = data.get("accounts")
    if accounts is not None and accounts.exclude(level=3).exists():
        raise ValidationError(tr_lazy("تفصیلی فقط به حساب معین مرتبط می‌شود."))
    if not instance.pk:
        if accounts is not None and accounts.filter(active=False).exists():
            raise ValidationError(tr_lazy("حساب جدید باید فعال باشد."))
        return
    old_ids = set(instance.accounts.values_list("pk",flat=True))
    new_ids = set(accounts.values_list("pk",flat=True)) if accounts is not None else set()
    if Account.objects.filter(pk__in=new_ids-old_ids,active=False).exists():
        raise ValidationError(tr_lazy("حساب جدید باید فعال باشد."))
    if JournalLine.objects.filter(detail=instance,account_id__in=old_ids-new_ids).exists():
        raise ValidationError(tr_lazy("ارتباط تفصیلی با حساب دارای سابقه قابل حذف نیست."))
    if not data.get("active") and instance.active:
        if JournalLine.objects.filter(detail=instance,journal__status__in=["registered","approved"]).exists():
            raise ValidationError(tr_lazy("تفصیلی در سند ثبت‌شده یا تأییدشده غیرقطعی استفاده شده است."))
        if Party.objects.filter(detail=instance,active=True).exists():
            raise ValidationError(tr_lazy("ابتدا طرف حساب فعال مرتبط را تعیین تکلیف کنید."))

def chart_tree(search=""):
    accounts = list(Account.objects.select_related("parent").order_by("code"))
    by_id = {a.pk: {"account":a,"children":[]} for a in accounts}
    roots = []
    for a in accounts:
        if a.parent_id in by_id:
            by_id[a.parent_id]["children"].append(by_id[a.pk])
        else:
            roots.append(by_id[a.pk])
    def prune(nodes):
        result = []
        for node in nodes:
            children = prune(node["children"])
            a = node["account"]
            if not search or search.casefold() in (a.code+" "+a.name).casefold() or children:
                node["children"] = children
                node["reasons"] = account_delete_reasons(a)
                result.append(node)
        return result
    return prune(roots)

def account_snapshot(a):
    return {"code":a.code,"name":a.name,"level":a.level,"parent":a.parent_id,
            "category":a.category,"is_treasury":a.is_treasury,"active":a.active}

def detail_snapshot(d):
    return {"code":d.code,"name":d.name,"active":d.active,
            "accounts":list(d.accounts.order_by("pk").values_list("pk",flat=True))}
