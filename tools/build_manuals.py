"""Build bilingual, printable documentation from the current Django models."""
from pathlib import Path
import os,json,html
ROOT=Path(__file__).resolve().parents[1]
os.chdir(ROOT)
import sys
sys.path.insert(0,str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE","dms_preview.settings")
import django
django.setup()
from django.apps import apps
from django.db.models import ForeignKey,ManyToManyField
CONTENT=json.loads("{\"fa\":{\"title\":\"راهنمای کاربری و فنی DMS\",\"subtitle\":\"فاز اول | نسخه ۲۱\",\"labels\":[\"ساختار فایل‌ها\",\"روابط اصلی پایگاه داده\",\"فرهنگ داده\",\"مدل\",\"فیلد\",\"نوع و رابطه\",\"فهرست روابط\",\"نام فایل و مدل‌ها بدون ترجمه حفظ شده‌اند.\"],\"sections\":[[\"دامنه سامانه\",\"DMS پیش‌نمایش یک سامانه مدیریت مالی برای یک شرکت و چند شعبه است. فاز اول شامل اطلاعات پایه، کدینگ، ثبت و تأیید سند، خرید و فروش، دریافت و پرداخت، هزینه، تسویه و گزارش‌هاست. فروشگاه، حقوق و دستمزد، دبیرخانه و انبار کامل برای فازهای بعدی هستند.\",\"واحد پیش‌فرض ریال است. چندارزی به فاز بعد موکول شده است. این بسته هویت ورود و دسترسی عملیاتی تکمیل‌شده ندارد و برای انتشار عمومی آماده نیست.\"],[\"شروع کار محلی\",\"Python 3.12 و وابستگی‌های requirements.txt را آماده کنید. در پوشه پروژه، فرمان‌های python manage.py migrate و سپس python manage.py runserver 127.0.0.1:8000 را اجرا کنید. برای داده آزمایشی می‌توانید در پایگاه خالی python manage.py seed_demo را اجرا کنید. این فرمان داده نمونه می‌سازد و برای داده واقعی در نظر گرفته نشده است.\",\"در مرورگر نشانی محلی نمایش‌داده‌شده را باز کنید. از راه‌اندازی مالی برای مشاهده مراحل شرکت، شعبه، سال مالی، کدینگ و حساب‌های پیش‌فرض استفاده کنید.\"],[\"اطلاعات پایه و کدینگ\",\"در اطلاعات پایه، شرکت، شعبه، سال و دوره مالی، واحد، کالا، طرف حساب و حساب‌ها را تعریف کنید. صفحه کدینگ نمونه پیش‌نمایش گروه، کل و معین را نشان می‌دهد. پس از بررسی، افزودن کدینگ پیشنهادی را انتخاب کنید. در صورت تداخل ساختاری نصب متوقف می‌شود.\",\"کد گروه یک رقم، کل دو رقم و معین سه رقم است. تفصیلی شناور هنگام تعریف طرف حساب هفت‌رقمی تخصیص می‌یابد. نمونه ترکیب 1، 10، 101 و 0000001 برابر 1101010000001 است. ارتباط تفصیلی با حساب معین را در اطلاعات پایه تفصیلی تنظیم کنید.\",\"در مدیریت درختی حساب‌ها، حساب بدون وابستگی قابل حذف است. حساب دارای سابقه را غیرفعال کنید. زیرحساب فعال، ارجاع پیش‌فرض و اسناد غیرقطعی ممکن است مانع غیرفعال‌سازی شوند. کدینگ قدیمی به صورت خودکار تبدیل نمی‌شود.\"],[\"گردش اسناد\",\"سند دستی یا عملیات مالی را با شعبه، سال، دوره و تاریخ مالی ثبت کنید. عملیات مالی سند حسابداری مرتبط در وضعیت ثبت‌شده و تأییدنشده ایجاد می‌کند. فقط سند تأییدشده یا قطعی در دفاتر رسمی دیده می‌شود.\",\"سند باید متوازن باشد و هر ردیف فقط بدهکار یا بستانکار باشد. مدیر پس از بررسی سند حسابداری آن را تأیید و در زمان مناسب قطعی می‌کند. اصلاح سند قطعی با سند مابه‌التفاوت مرتبط انجام می‌شود.\"],[\"فاکتور و تسویه\",\"در فاکتور چندردیفی کالا، تعداد، قیمت، تخفیف و مالیات را وارد کنید. تخفیف کل بین ردیف‌ها توزیع می‌شود. مالیات ورودی کاربر است و نرخ قانونی خودکار تعیین نمی‌شود.\",\"برای دریافت یا پرداخت، طرف حساب و حساب صندوق یا بانک را انتخاب کنید. تخصیص تسویه را به فاکتور مرتبط ثبت کنید. گزارش مانده فاکتورها فقط اسناد و تسویه‌های دارای سند تأییدشده یا قطعی را لحاظ می‌کند.\"],[\"پیوست، تاریخچه و گزارش\",\"در جزئیات سند، پیوست PDF یا JPG و تاریخچه رویدادها را بررسی کنید. افزودن پیوست تا پیش از بسته‌شدن سال مالی ممکن است. پس از بستن سال، تغییر پیوست مجاز نیست.\",\"در مرکز گزارش‌ها سال، شعبه و بازه تاریخ را انتخاب کنید. تراز آزمایشی، دفاتر، صورت‌های مالی و گردش تفصیلی را بررسی کنید. نسخه چاپی HTML را می‌توان از مرورگر به PDF ذخیره کرد.\"],[\"ترجیحات و زبان\",\"از بالای منو فارسی یا English را انتخاب کنید. رابط فارسی راست‌به‌چپ و انگلیسی چپ‌به‌راست است. نام‌های واردشده توسط شرکت و اطلاعات اسناد ترجمه نمی‌شوند.\",\"در تنظیمات شخصی تم، اندازه فونت و تراکم جدول را انتخاب کنید. مهلت ویرایش پیش‌فرض ۳ روز و حداکثر ۴۵ روز است. در پیش‌نمایش تنظیمات به local-preview متصل است و اتصال به حساب واقعی هنوز برقرار نیست.\"],[\"معماری و فایل‌ها\",\"برنامه یک پروژه Django با ماژول accounting است. تنظیمات پیش‌نمایش در dms_preview/settings.py و مسیرها در accounting/urls.py قرار دارند. مدل‌ها در accounting/models.py و مهاجرت‌ها در accounting/migrations هستند.\",\"منطق ثبت و تأیید در services.py، عملیات مالی در operations.py، اصلاح در revisions.py و corrections.py، تسویه در settlements.py و گزارش‌ها در reports.py و report_center.py قرار دارند. قالب‌ها در templates و فایل‌های ظاهری در static هستند.\"],[\"نگهداری و پذیرش\",\"برای آزمون محلی python manage.py test accounting و python manage.py makemigrations --check --dry-run را اجرا کنید. تمرین python tools/maintenance_drill.py بازآوری SQLite و پیوست نمونه را در پوشه موقت بررسی می‌کند.\",\"برای PostgreSQL مقصد، پشتیبان منطقی و پیوست‌های هم‌زمان را در محیط جدا بازآوری و شمار اسناد، تراز و پیوست‌ها را مقایسه کنید. پیش از انتقال، نسخه کد و زمان پشتیبان را ثبت کنید. پذیرش VPS و تأیید حسابدار همچنان لازم است.\"],[\"تنظیم مهلت در پیش‌نمایش\",\"برای شناسه مرجع، فرمان python manage.py set_edit_days local-preview 5 --changed-by operator مهلت را ۵ روز می‌کند. صفر ویرایش و ابطال را غیرفعال می‌کند. مقدار از زمان اولین ثبت محاسبه می‌شود.\",\"این فرمان برای محیط محلی است. هویت رویدادها در پیش‌نمایش local-preview ثبت می‌شود و بهره‌برداری عملیاتی هنوز تأیید نشده است.\"]]},\"en\":{\"title\":\"DMS User and Technical Guide\",\"subtitle\":\"Phase 1 | Version 21\",\"labels\":[\"File structure\",\"Core database relationships\",\"Data dictionary\",\"Model\",\"Field\",\"Type and relation\",\"Relationship index\",\"File and model identifiers remain unchanged.\"],\"sections\":[[\"Scope\",\"DMS is a preview financial management application for one company and multiple branches. Phase 1 covers master data, the chart of accounts, journals, purchasing, sales, receipts, payments, expenses, settlement and reports. The online shop, payroll, correspondence and full inventory modules are deferred.\",\"The default currency is the rial. Multi-currency is deferred. Operational identity and access are incomplete, so this preview is not ready for public deployment.\"],[\"Local start\",\"Prepare Python 3.12 and the packages in requirements.txt. In the project folder run python manage.py migrate, then python manage.py runserver 127.0.0.1:8000. On an empty preview database, python manage.py seed_demo creates sample data. Do not use the sample command with real data.\",\"Open the local address displayed in the terminal. The financial setup page shows the company, branch, fiscal year, chart and default posting account steps.\"],[\"Master data and chart\",\"Define the company, branches, fiscal years and periods, units, items, parties and accounts under Master data. Sample chart previews the group, general and subsidiary accounts. Confirm installation after review. Structural conflicts stop installation.\",\"Group codes have one digit, general codes two and subsidiary codes three. A seven-digit floating detail is assigned when a party is created. The example 1, 10, 101 and 0000001 displays as 1101010000001. Link the detail to its subsidiary account in master data.\",\"The chart tree allows deletion of unreferenced accounts. Use deactivation for accounts with history. Active children, default posting references and unfinalized journals can block deactivation. Legacy codes are not automatically converted.\"],[\"Journal workflow\",\"Register a manual journal or financial operation with branch, fiscal year, period and financial date. An operation generates a registered, unapproved journal. Only approved and finalized journals appear in official ledgers.\",\"A journal must balance, and each line must be either debit or credit. Review and approve the journal, then finalize it when appropriate. A finalized journal is adjusted through a linked difference journal.\"],[\"Invoices and settlement\",\"Enter items, quantities, prices, discounts and tax on a multi-line invoice. The header discount is distributed across lines. Tax is entered by the operator and no statutory rate is automatically selected.\",\"For receipts and payments, select the party and cash or bank account. Allocate the payment to an invoice. Invoice balances include only approved or finalized journals and settlements.\"],[\"Attachments and reports\",\"Inspect PDF or JPG attachments and the event history in document details. Attachments can be added before the fiscal year closes. Closed years do not permit attachment changes.\",\"In Report center select the year, branch and date range. Review trial balance, ledgers, statements and detail movement. The browser print view can be saved as PDF.\"],[\"Preferences and language\",\"Choose Persian or English above the menu. Persian uses right-to-left layout and English uses left-to-right layout. Company-entered names and document data remain in their original language.\",\"Personal settings include theme, font size and table density. The default editing window is 3 days, with a maximum of 45. Preview settings use local-preview; connection to real user accounts is incomplete.\"],[\"Architecture and files\",\"The application is a Django project with the accounting module. Preview settings live in dms_preview/settings.py and routes in accounting/urls.py. Models are in accounting/models.py and migrations in accounting/migrations.\",\"Posting and approval are in services.py, financial operations in operations.py, revisions in revisions.py and corrections.py, settlement in settlements.py and reports in reports.py and report_center.py. Templates and static files live under accounting.\"],[\"Maintenance and acceptance\",\"Run python manage.py test accounting and python manage.py makemigrations --check --dry-run locally. The command python tools/maintenance_drill.py checks SQLite and sample attachment restoration in a temporary directory.\",\"For the destination PostgreSQL environment, restore a logical backup and matching attachments in a separate environment. Compare document counts, balances and files. Record the code version and backup time before transfer. VPS acceptance and accountant sign-off remain outstanding.\"],[\"Preview editing window\",\"The command python manage.py set_edit_days local-preview 5 --changed-by operator sets the reference window to 5 days. Zero disables revision and voiding. The window starts at first registration.\",\"This command is for local preview use. Preview events use local-preview as the actor reference. Operational deployment has not been accepted.\"]]}}")
OUT=ROOT/"docs"/"bilingual"
OUT.mkdir(parents=True,exist_ok=True)
def write(name,text): (OUT/name).write_text(text,encoding="utf-8")
def esc(v): return html.escape(str(v),quote=True)
models=list(apps.get_app_config("accounting").get_models())
relations=[]
dictionary=[]
for model in models:
 fields=[]
 for f in list(model._meta.local_fields)+list(model._meta.local_many_to_many):
  target=f.remote_field.model.__name__ if f.is_relation else None
  kind=f.__class__.__name__
  if target:
   kind+=" -> "+target
   relations.append((target,model.__name__,f.name, bool(f.many_to_many),bool(getattr(f,"null",False))))
  fields.append((f.name,kind+(" (nullable)" if getattr(f,"null",False) else "")))
 dictionary.append((model.__name__,fields))
mmd=["erDiagram"]
for source,target,field,many,nullable in relations:
 mmd.append(f'  {source} { "}o--o{" if many else "o|--o{" if nullable else "||--o{" } {target} : {field}')
write("database-relations.mmd","\n".join(mmd)+"\n")
# Each row repeats entities to keep the overview legible. The full graph is in the Mermaid file.
rows=[("Company","Branch","Journal"),("FiscalYear","FiscalPeriod","Journal"),
      ("Journal","JournalLine","Account"),("Detail","JournalLine","Journal"),
      ("FinancialDocument","InvoiceLine","Item"),("FinancialDocument","Allocation","FinancialDocument"),
      ("Party","Detail","Account"),("Company","PostingDefaults","Account")]
def svg_start(w,h):
 return f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}"><rect width="100%" height="100%" fill="#f3f6fa"/>'
def box(x,y,label):
 return f'<rect x="{x}" y="{y}" width="205" height="42" rx="8" fill="#ffffff" stroke="#326185"/><text x="{x+102}" y="{y+26}" text-anchor="middle" font-family="Consolas,Arial" font-size="15" fill="#153650">{esc(label)}</text>'
# Rows are conceptual paths, with exact field-level relationships in the index.
svg=svg_start(730, len(rows)*60+28)
for i,row in enumerate(rows):
 y=14+i*60
 for j,label in enumerate(row): svg+=box(12+j*250,y,label)
 for x in (217,467):
  svg+=f'<path d="M{x+3} {y+21} h36" stroke="#387aa0" stroke-width="2"/><path d="M{x+33} {y+16} l7 5 -7 5" fill="none" stroke="#387aa0" stroke-width="2"/>'
svg+="</svg>"
# The overview uses undirected associations to avoid implying FK direction.
svg=svg.replace('<path d="M','<path d="M')
write("database-overview.svg",svg)
tree=["DMS/","  manage.py","  requirements.txt","  dms_preview/","    settings.py","    urls.py","    pg_test_settings.py",
      "  accounting/","    models.py","    services.py","    operations.py","    revisions.py","    corrections.py",
      "    chart_template.py","    chart_rules.py","    reports.py","    report_center.py","    personal_settings.py",
      "    urls.py","    migrations/","    templates/accounting/","    static/accounting/","    management/commands/",
      "  tools/","    maintenance_drill.py","    build_manuals.py","    render_manuals.cjs","  docs/bilingual/"]
tree_svg=svg_start(730,len(tree)*22+24)
for i,line in enumerate(tree):
 tree_svg+=f'<text x="20" y="{24+i*22}" font-family="Consolas,monospace" font-size="15" fill="#153650" xml:space="preserve">{esc(line)}</text>'
tree_svg+="</svg>"
write("file-structure.svg",tree_svg)
for lang,doc in CONTENT.items():
 labels=doc["labels"]; rtl=lang=="fa"
 text=[doc["title"],doc["subtitle"],""]
 body=[f'<header><p class="eyebrow">DMS / PHASE 1</p><h1>{esc(doc["title"])}</h1><p>{esc(doc["subtitle"])}</p></header>']
 for i,section in enumerate(doc["sections"],1):
  heading,*paras=section
  text += [f"{i}. {heading}",*paras,""]
  body.append(f'<section><h2>{i}. {esc(heading)}</h2>'+''.join(f'<p>{esc(p)}</p>' for p in paras)+'</section>')
 body.append(f'<section class="diagram"><h2>{esc(labels[0])}</h2><pre>{esc(chr(10).join(tree))}</pre></section>')
 text += [labels[0],*tree,""]
 body.append(f'<section class="diagram"><h2>{esc(labels[1])}</h2><p>{esc(labels[7])}</p>{svg}</section>')
 text += [labels[1],"database-overview.svg",""]
 body.append(f'<section><h2>{esc(labels[6])}</h2><p>{esc(labels[7])}</p><ul>')
 text.append(labels[6])
 for source,target,field,many,nullable in relations:
  line=f"{target}.{field} -> {source}"+(" [M:N]" if many else " [0..1]" if nullable else "")
  text.append(line); body.append(f'<li dir="ltr"><code>{esc(line)}</code></li>')
 body.append('</ul></section>')
 body.append(f'<section><h2>{esc(labels[2])}</h2>')
 text += ["",labels[2]]
 for model,fields in dictionary:
  text += [model,*[f"  {n}: {t}" for n,t in fields],""]
  body.append(f'<article><h3 dir="ltr">{esc(model)}</h3><table dir="ltr"><thead><tr><th>{esc(labels[4])}</th><th>{esc(labels[5])}</th></tr></thead><tbody>')
  for n,t in fields: body.append(f'<tr><td><code>{esc(n)}</code></td><td>{esc(t)}</td></tr>')
  body.append('</tbody></table></article>')
 body.append('</section>')
 css='''@page {size:A4; margin:18mm} *{box-sizing:border-box} body{font-family:Tahoma,Arial,sans-serif;color:#18324b;line-height:1.75;font-size:11pt;margin:0} header{border-bottom:3px solid #347da3;padding:10mm 0 5mm;margin-bottom:8mm} .eyebrow{letter-spacing:2px;color:#347da3;font-size:9pt} h1{font-size:25pt;line-height:1.4;margin:0} h2{font-size:15pt;color:#205d80;border-bottom:1px solid #cbd9e2;padding-bottom:2mm;margin-top:8mm;break-after:avoid} h3{font-size:12pt;margin:5mm 0 1mm;break-after:avoid} p{margin:2mm 0 3mm} article{break-inside:avoid} table{width:100%;border-collapse:collapse;font:9pt/1.5 Consolas,Arial} td,th{border:1px solid #d5dfe6;padding:1.5mm;text-align:left} th{background:#e8f0f5} code,pre{font-family:Consolas,Arial,monospace} pre{direction:ltr;text-align:left;font-size:9pt;line-height:1.4;background:#f3f6fa;padding:4mm;white-space:pre-wrap} svg{width:100%;height:auto} .diagram{break-before:page} li{font-size:9pt;line-height:1.5}'''
 page=f'<!doctype html><html lang="{lang}" dir="{"rtl" if rtl else "ltr"}"><head><meta charset="utf-8"><title>{esc(doc["title"])}</title><style>{css}</style></head><body>'+''.join(body)+'</body></html>'
 write(f"DMS-Guide-{lang}.txt","\n".join(text))
 write(f"DMS-Guide-{lang}.html",page)
