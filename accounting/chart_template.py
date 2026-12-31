from django.db import transaction
from .models import Account

GROUPS=[("1","دارایی","asset"),("2","بدهی","liability"),("3","حقوق مالکانه","equity"),
        ("4","درآمد","revenue"),("5","بهای خرید","expense"),("6","هزینه","expense"),
        ("7","حساب‌های انتظامی","memorandum")]
GENERALS=[("10","نقد و بانک","1"),("12","دریافتنی","1"),("13","مالیات دریافتنی","1"),
          ("20","پرداختنی","2"),("23","مالیات پرداختنی","2"),("30","سرمایه","3"),
          ("40","درآمد فروش","4"),("50","خرید","5"),("60","هزینه‌های عمومی","6")]
SUBS=[("102","صندوق","10","asset",True),("101","بانک","10","asset",True),
      ("120","حساب‌های دریافتنی","12","asset",False),("130","مالیات خرید","13","asset",False),
      ("200","حساب‌های پرداختنی","20","liability",False),("230","مالیات فروش","23","liability",False),
      ("300","سرمایه مالکانه","30","equity",False),("400","فروش","40","revenue",False),
      ("500","خرید","50","expense",False),("600","هزینه","60","expense",False)]

@transaction.atomic
def install_chart():
    accounts={}
    def obtain(code,name,level,category,parent=None,treasury=False):
        obj,created=Account.objects.get_or_create(code=code,defaults={"name":name,"level":level,
          "category":category,"parent":parent,"is_treasury":treasury})
        if obj.level!=level or obj.parent_id!=(parent.pk if parent else None) or obj.category!=category:
            raise ValueError(f"کد {code} با ساختار موجود تداخل دارد")
        accounts[code]=obj
        return obj
    for code,name,category in GROUPS: obtain(code,name,1,category)
    for code,name,parent in GENERALS:
        obtain(code,name,2,accounts[parent].category,accounts[parent])
    for code,name,parent,category,treasury in SUBS:
        obtain(code,name,3,category,accounts[parent],treasury)
    return accounts
