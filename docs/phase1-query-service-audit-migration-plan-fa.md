# ممیزی Query، View، Service و روابط — برنامه Migration/Backfill فاز اول

وضعیت: **گزارش ممیزی ایستا و برنامه پیشنهادی؛ بدون تغییر کد اجرایی یا داده**
تاریخ: 2026-12-31
مبنای کد: شاخه `main`، commit پایه PR3: `1e6344dcb9980a23e1b76eb8f0a2e99cdca2fc4ee0940643a4229365b6c2af0e`
دامنه: DMS Phase 1 — یک شرکت، چند شعبه، حسابداری و عملیات مالی ریالی

## 1. تصمیم‌های محصول و مرز فاز اول

این ممیزی بر اساس تصمیم‌های قطعی زیر انجام می‌شود:

1. فقط یک شرکت در سامانه و چند شعبه عملیاتی زیرمجموعه آن وجود دارد.
2. کدینگ حساب و مجموعه تفصیلی‌ها بین همه شعب مشترک است.
3. Party، Unit و Item (کالا و خدمات) اطلاعات پایه مشترک شرکت هستند.
4. تمام ردیف‌های فاکتور خرید و فروش الزاماً به Item معتبر متصل‌اند؛ شرح آزاد برای ردیف فاکتور مجاز نیست.
5. کالا و خدمت هر دو جزء کاتالوگ پایه‌اند؛ نوع/طبقه‌بندی کالا یا خدمت باید در طراحی مدل و اعتبارسنجی صریح شود.
6. فاکتورها صرفاً اسناد مالی ریالی‌اند. Quantity فقط مبنای محاسبه مبلغ ردیف است و به معنی موجودی نیست.
7. **انبار، Warehouse در رابط و عملیات فاز اول، موجودی، گردش انبار، رسید، حواله، انتقال کالا و هرگونه اثر انباری فاکتور خارج از محدوده فاز اول‌اند.** ماژول انبار در فاز بعدی جداگانه و ماژولار طراحی می‌شود.
8. هیچ سند، Query یا سرویس فاز اول نباید به ثبت/کنترل موجودی یا عملیات انبار وابستگی داشته باشد.
9. اشتراک اطلاعات پایه به معنی مجاز بودن دسترسی همه کاربران نیست؛ مجوز مشاهده/ایجاد/ویرایش همچنان لازم است.
10. تغییرات فقط در شاخه مستقل و PR؛ هیچ تغییری مستقیم روی main، Production یا VPS انجام نمی‌شود.

## 2. روش و محدودیت ممیزی

فایل‌های زیر از main خوانده و به‌صورت ایستا بررسی شدند:

- `accounting/models.py`
- `accounting/views.py`
- `accounting/form_views.py`
- `accounting/invoice_views.py`
- `accounting/forms.py`
- `accounting/master_views.py`
- `accounting/report_views.py`
- `accounting/print_views.py`
- `accounting/operations.py`
- `accounting/services.py`
- `accounting/revisions.py`
- `accounting/settlements.py`
- `accounting/attachments.py`
- `accounting/posting_defaults.py`
- `accounting/reports.py`
- `accounting/urls.py`
- `dms_preview/urls.py`

این گزارش ممیزی ایستا روی فایل‌های فوق است، نه ادعای اجرای تمام تست‌ها یا بررسی تمام فایل‌های مخزن. دیتابیس عملیاتی یا VPS بررسی نشده و تعداد/کیفیت واقعی داده‌ها هنوز نامعلوم است. فایل‌های گزارش/چاپ/بستن دوره/تطبیق/مرکز گزارش و سایر Viewهای باقی‌مانده باید در دور تکمیلی audit خط‌به‌خط پوشش داده شوند؛ مواردی که در این سند ذکر نشده‌اند «تأییدشده» تلقی نمی‌شوند.

## 3. طبقه‌بندی مالکیت داده

| موجودیت | دامنه مصوب | نکته ممیزی |
|---|---|---|
| Company | شرکت یگانه | ایجاد هم‌زمان شرکت دوم باید در سطح DB/service مهار شود |
| Branch | متعلق به Company | هر سند عملیاتی باید شعبه معتبر داشته باشد |
| Account | مشترک | کدینگ یگانه؛ بدون تفکیک شعبه |
| Detail | مشترک | تفصیلی مشترک؛ رابطه حساب/تفصیلی باید معتبر بماند |
| Party | مشترک | مانده و گردش مالی Party همچنان تابع scope اسناد است |
| Unit | مشترک | مرجع واحدهای سنجش |
| Item | مشترک | کاتالوگ اجباری کالا/خدمت؛ نوع آن باید روشن باشد |
| FiscalYear / FiscalPeriod | سطح شرکت یگانه | سازگاری سال/دوره/تاریخ باید enforce شود |
| PostingDefaults | سطح شرکت | یک تنظیمات معتبر برای شرکت یگانه |
| FinancialDocument | شعبه‌ای | سند مالی ریالی و فاقد اثر انبار |
| Journal | شعبه‌ای | سند حسابداری متعلق به شعبه |
| JournalLine | از Journal | Account/Detail از کاتالوگ مشترک |
| InvoiceLine | از FinancialDocument | Item اجباری و معتبر؛ بدون موجودی |
| Allocation | وابسته به دو سند | سیاست فعلی هم‌شعبه‌ای است؛ نیازمند تصمیم محصول برای تغییر |
| DocumentEvent / Attachment | متعلق به سند واقعی | object_type/object_id آزاد مرز امنیتی کافی نیست |
| Warehouse | فازهای بعدی | از گردش و رابط فاز اول خارج؛ فعلاً حذف فیزیکی نشود |

## 4. یافته‌های روابط و قیود

### 4.1 شرکت و شعبه
- `Branch.company` FK اجباری دارد و قید یکتایی کد شعبه در محدوده شرکت وجود دارد.
- فرم شرکت فقط هنگام ایجاد، وجود Company قبلی را بررسی می‌کند؛ این کنترل به‌تنهایی invariant دیتابیس نیست و race condition یا مسیرهای خارج از فرم را نمی‌بندد.
- برنامه اصلاح: قید تک‌شرکتی قابل اتکا (با طراحی سازگار SQLite/PostgreSQL) و سرویس تراکنشی؛ پیش از آن تعداد Company واقعی باید audit شود.

### 4.2 حساب، تفصیلی و اطلاعات پایه
- Account، Detail، Party، Unit و Item در مدل فعلی FK شرکت/شعبه ندارند؛ این با تصمیم «کاتالوگ مشترک» سازگار است و نباید صرفاً برای افزودن فیلد تکراری company_id تغییر کند.
- Account.code، Detail.code، Party.code، Unit.name و Item.code در مدل فعلی یکتا هستند.
- Item در مدل فعلی FK اجباری Unit دارد، اما فیلد صریح نوع کالا/خدمت در مدل مشاهده‌شده وجود ندارد؛ این کمبود باید پیش از توسعه کاتالوگ تعیین تکلیف شود.
- Item.active وجود دارد و InvoiceItem فرم، Item فعال را انتخاب می‌کند.
- InvoiceLine.item در مدل FK اجباری و PROTECT است؛ این با الزام کاتالوگ سازگار است. ردیف فاقد Item نباید وارد شود.
- حذف فیزیکی Item/Unit/Account/Detail/Party دارای سوابق به‌واسطه PROTECT یا روابط محافظت‌شده باید ممنوع بماند؛ غیرفعال‌سازی الگوی مناسب است.

### 4.3 اسناد و دوره مالی
- FinancialDocument به Branch و FiscalYear متصل است.
- Journal به Branch، FiscalYear و FiscalPeriod متصل است و می‌تواند به FinancialDocument منشأ ارجاع دهد.
- check_period در services.py تعلق Period به Year و بازه تاریخ را بررسی می‌کند.
- این کنترل‌ها در لایه سرویس‌اند؛ مسیرهای مستقیم ORM یا سرویس‌های دیگر ممکن است آن را دور بزنند. قیدهای چندستونی/اعتبارسنجی مرکزی باید متناسب با DB طراحی شوند.
- تطابق Branch و Year سند Journal با FinancialDocument.source باید در سرویس و تست enforce شود؛ در مدل فعلی FK ساده این تطابق را تضمین نمی‌کند.
- JournalLine به Journal، Account و Detail وصل است؛ validate_lines رابطه فعال بودن حساب و ارتباط Detail با Account را بررسی می‌کند.

### 4.4 Allocation
- Allocation دو FK به FinancialDocument دارد.
- settlements.allocate نوع پرداخت/فاکتور، طرف حساب، شعبه و سال را کنترل می‌کند و فعلاً cross-branch را رد می‌کند.
- این رفتار را تغییر ندهید تا سیاست تسویه بین‌شعبه‌ای جداگانه تصویب شود. برای فاز اول، همین محدودیت باید به‌عنوان رفتار موجود مستند و تست شود، نه اینکه بدون تصمیم تغییر کند.

### 4.5 رویداد و پیوست
- DocumentEvent و Attachment با object_type/object_id آزاد به سند اشاره می‌کنند؛ FK واقعی به هدف ندارند.
- history_context، attachment_download و مسیرهای جزئیات باید دامنه سند مالک را کنترل کنند.
- add_attachment نوع و وجود هدف را بررسی می‌کند، اما احراز هویت/مجوز و scope شعبه در آن دیده نمی‌شود.
- Attachment.year باید با سال مالی سند مالک سازگار باشد؛ سرویس فعلی آن را از سند می‌گیرد که نکته مثبت است.
- migration آینده باید رکوردهای orphan/نوع نامعتبر را گزارش کند؛ هدف مبهم را خودکار حدس نزند.

## 5. ماتریس Query و View

| مسیر/فایل | شواهد فعلی | ریسک/اقدام |
|---|---|---|
| `dms_preview/urls.py` | تمام accounting.urls بدون لایه auth در URLconf ریشه include شده | بحرانی: همه endpointها deny-by-default و احراز هویت لازم دارند |
| `views.dashboard` | Query عمومی Journal و FinancialDocument؛ سال پیش‌فرض آخرین سال | بحرانی: dashboard باید از context شعب مجاز و مجوز گزارش شرکت استفاده کند |
| `views.journal_list` | Journal.objects عمومی | بحرانی: scope شعبه اجباری |
| `views.journal_detail` | get_object_or_404 بر اساس pk | بحرانی: IDOR؛ ابتدا QuerySet scoped |
| `views.trial_balance` | official_lines و سال بدون Branch scope | بحرانی: فقط مجوز تجمیعی یا شعب مجاز |
| `views.operations` | FinancialDocument.objects عمومی | بحرانی: scope شعبه اجباری |
| `views.operation_detail` | دریافت سند بر اساس pk | بحرانی: IDOR و history/attachments |
| `form_views.operation_create` | فرم شعبه عمومی و actor ثابت local-preview | بحرانی: Branch از context مجاز؛ actor از هویت معتبر |
| `form_views.journal_create` | فرم شعبه عمومی و actor ثابت | بحرانی: context و مجوز |
| `form_views.journal_transition` | دریافت Journal با pk و actor ثابت | بحرانی: scoped lookup و مجوز تغییر وضعیت |
| `invoice_views.InvoiceHeader` | Branch/Year/Period/Party و حساب‌ها از QuerySet عمومی | بالا/بحرانی: فیلدهای مشترک مجوزدار؛ Branch محدود به عضویت |
| `invoice_views.InvoiceItem` | Item فعال اجباری | سازگار با تصمیم محصول؛ Item باید فعال و از کاتالوگ مشترک باشد |
| `invoice_views.invoice_compose` | سند ویرایش با pk عمومی؛ actor ثابت | بحرانی: scoped lookup؛ هر ردیف Item معتبر؛ بدون Warehouse/stock |
| `forms.OperationForm` | Branch عمومی؛ Item اختیاری در فرم عمومی | ناسازگار برای فاکتورهای sale/purchase در این مسیر؛ Item باید در فرم فاکتور اجباری باشد؛ فرم عمومی فقط در صورت استفاده واقعی اصلاح شود |
| `master_views.catalog_list` | model.objects عمومی برای کاتالوگ‌ها | بالا: کاتالوگ مشترک ولی مجوز مشاهده لازم |
| `master_views.catalog_edit` | get_object_or_404 عمومی؛ actor ثابت | بالا: مجوز تغییر، actor معتبر، غیرفعال‌سازی به‌جای حذف |
| `report_views.financial_report` | Branch اختیاری؛ branch خالی یعنی گزارش تجمیعی | بحرانی: branch خالی فقط با مجوز صریح گزارش شرکت |
| `report_views.history_context` | event/attachment با object_type/object_id | بحرانی: از سند scoped شده مشتق شود |
| `report_views.attachment_add` | upload و actor ثابت؛ بدون بررسی auth در View | بحرانی: scoped target + permission + محدودیت فایل |
| `report_views.attachment_download` | Attachment با pk عمومی | بحرانی: دسترسی به سند مالک قبل از بازکردن فایل |
| `print_views.*` | Journal/FinancialDocument با pk مستقیم | بحرانی: چاپ نیز endpoint داده است و باید scope داشته باشد |
| `reports.ledger/trial` | branch=None به معنی تمام شعب | بحرانی: API گزارش باید دامنه را از caller مجاز دریافت کند، نه از اختیاری بودن فیلتر |
| `settlements.allocate` | بررسی نوع، Party، Branch و Year | مثبت: cross-branch رد می‌شود؛ auth و scope actor همچنان باید بیرون/داخل سرویس enforce شود |
| `attachments.add_attachment` | نوع هدف، سال بسته و supersedes بررسی می‌شود | بالا: target scoped و actor معتبر لازم است |

**قاعده معماری:** branch filter اختیاری، مرز امنیتی نیست. برای عملیات شعبه‌ای، دامنه مجاز باید از context سمت سرور تعیین شود. گزارش تجمیعی شرکت فقط از مسیر جداگانه و مجوز صریح انجام شود. مخفی‌کردن گزینه شعبه یا منو جای Query scoping را نمی‌گیرد.

## 6. ممیزی سرویس‌ها و جریان ثبت مالی

### 6.1 ثبت فاکتور
- `invoice_rows` محاسبه مبلغ، تخفیف، مالیات و جمع ریالی را انجام می‌دهد.
- `InvoiceLine.item` اجباری است و InvoiceItem فرم Item فعال را الزام می‌کند.
- `register_operation` FinancialDocument، InvoiceLine و Journal را در تراکنش ثبت می‌کند.
- هیچ ثبت موجودی/گردش انبار در این مسیر مشاهده نشد؛ این ویژگی باید حفظ شود.
- فاکتور باید صرفاً بر پایه کاتالوگ Item و Unit معتبر محاسبه شود. شرح header سند می‌تواند توضیح کلی باشد، اما جای Item در ردیف را نمی‌گیرد.
- در مدل فعلی Item فقط Unit دارد؛ نوع کالا/خدمت و سیاست سازگاری واحد باید در طراحی تکمیلی مشخص شود.

### 6.2 ثبت Journal
- `register_journal` سال و دوره را lock و check_period را اجرا می‌کند، ردیف‌ها را validate و شماره‌گذاری را در تراکنش انجام می‌دهد.
- Branch فعال بودن و تعلق آن به شرکت یگانه باید به شکل یکسان در سرویس اعمال شود.
- سازگاری Branch/Year/Period/Source باید یک invariant واحد باشد.

### 6.3 actor و رویداد
- Viewهای فعلی actor را با رشته ثابت `local-preview` می‌فرستند.
- actor_reference رشته آزاد است و FK به User نیست.
- تا ایجاد هویت معتبر، این مقدار صرفاً داده تاریخی/محیط preview محسوب شود؛ در migration نباید به یک شخص واقعی نسبت داده شود.
- در طراحی آینده actor از request.user/context احراز هویت‌شده استخراج و به سرویس تزریق شود؛ ورودی actor از فرم/درخواست کاربر پذیرفته نشود.
- حفظ actor تاریخی و افزودن شناسه actor جدید باید بدون بازنویسی تاریخچه انجام شود.

### 6.4 PostingDefaults
- `defaults_for(company=None)` در نبود company، اولین PostingDefaults را می‌خواند.
- چون محصول تک‌شرکتی است، رفتار باید به «تنظیم یگانه شرکت» متکی شود؛ اگر داده بیش از یک شرکت/تنظیم وجود داشت، خطای invariant بدهد، نه انتخاب تصادفی first().

## 7. سیاست فاز اول برای Item و فاکتور

1. Item کاتالوگ مشترک شرکت است.
2. Item باید نوع صریح «کالا» یا «خدمت» داشته باشد؛ این فیلد در مدل فعلی مشاهده نشده و باید در طراحی اصلاح مدل بیاید.
3. InvoiceLine.item اجباری باقی می‌ماند؛ ردیف آزاد/بدون Item ممنوع است.
4. Item غیرفعال برای فاکتور جدید قابل انتخاب نیست؛ سوابق قبلی باید قابل نمایش بمانند.
5. Unit از Item معتبر و مشترک می‌آید؛ واحد دلخواه آزاد برای هر ردیف مجاز نیست مگر تصمیم محصول جداگانه.
6. Quantity و Unit Price و Discount و Tax صرفاً مقادیر مالی/محاسباتی فاکتور هستند.
7. هیچ اعتبارسنجی موجودی، انتخاب Warehouse، stock movement یا posting انباری در فاز اول وجود ندارد.
8. اگر داده قدیمی Item ندارد یا به Item نامعتبر اشاره می‌کند، backfill فقط با mapping مستند و تأییدشده انجام می‌شود؛ شرح آزاد خودکار به Item تبدیل نمی‌شود.

## 8. برنامه Migration و Backfill پیشنهادی

### مرحله 0 — تثبیت مبنا و backup
- تثبیت commit و نسخه schema واقعی.
- تهیه backup سازگار و آزمون restore روی Sandbox.
- استخراج تعداد رکوردها و checksum/گزارش اولیه؛ بدون تغییر داده.
- محیط Production/VPS در این مرحله لمس نمی‌شود.

### مرحله 1 — Data profiling فقط خواندنی
گزارش تعداد و کیفیت:
- Company، Branch و Branchهای بدون Company.
- FiscalYear/FiscalPeriod و هم‌پوشانی یا دوره خارج از سال.
- Account/Detail و رابطه Detail.accounts.
- Party و Detail یتیم/تکراری.
- Unit و Item؛ کدهای تکراری، Unit نامعتبر، Item بدون نوع، Item غیرفعال مورد استفاده.
- FinancialDocument و Journal؛ Branch/Year/Date و وضعیت.
- Journal.source و سازگاری Branch/Year/Date سند منشأ.
- JournalLine و InvoiceLine؛ ردیف‌های orphan، Item/Unit و مبالغ.
- Allocation؛ نوع سند، Party، Branch، Year، جمع تخصیص‌ها.
- Attachment/DocumentEvent؛ object_type ناشناخته، object_id بدون هدف، Attachment.year ناسازگار.
- NumberCounter در برابر شماره‌های واقعی هر نوع سند.
- Warehouse فقط برای inventory metadata/reporting؛ **هیچ عملیات انبار یا موجودی به فاز اول اضافه نمی‌شود و هیچ Warehouse backfill اجرایی در فاز اول انجام نمی‌شود.**

### مرحله 2 — تصمیم و mapping
- هر Company اضافی یا داده متعارض نیازمند تصمیم صریح؛ ادغام خودکار ممنوع.
- Branch فاقد مالکیت معتبر به‌صورت خودکار به شرکت/شعبه‌ای منتسب نشود.
- Item فاقد نوع، Item تکراری، Unit نامعتبر یا InvoiceLine بدون Item وارد quarantine/report شود.
- mapping Item فقط بر اساس کد/شناسه و شواهد قطعی؛ نام مشابه به‌تنهایی کافی نیست.
- رویداد/پیوست orphan حذف نشود؛ گزارش و تصمیم جداگانه.
- local-preview حفظ شود و به هویت واقعی تبدیل نشود.

### مرحله 3 — schema migration
پس از تأیید profiling و mapping:
- قید تک‌شرکتی و قواعد یکتایی مورد نیاز با پشتیبانی DB هدف.
- افزودن نوع صریح Item (کالا/خدمت) با migration دو مرحله‌ای: nullable/backfill/validation سپس NOT NULL/constraint.
- حفظ InvoiceLine.item به‌عنوان FK اجباری؛ اگر داده نامعتبر موجود باشد ابتدا remediation لازم است، نه nullable کردن دائمی.
- قیدها/اعتبارسنجی سازگاری FiscalPeriod/FiscalYear و Journal/FinancialDocument.
- طراحی ارجاع دامنه‌ای Attachment/DocumentEvent؛ اگر FK polymorphic مستقیم ممکن نیست، registry/owner reference محدود و enforce شده طراحی شود.
- تغییرات غیرمرتبط با فاز اول مانند StockTransfer/StockMovement/Warehouse workflow ممنوع.

### مرحله 4 — Backfill کنترل‌شده
- اجرای data migration فقط روی clone Sandbox.
- حفظ PKها، شماره اسناد، تاریخ‌ها، مبالغ، وضعیت‌ها و تاریخچه رویدادها.
- اجرای mapping فقط برای مواردی که تأیید شده‌اند.
- موارد مبهم در گزارش exception باقی بمانند و migration در صورت وجود blocker fail closed کند.
- اجرای مجدد باید idempotent باشد یا به‌صورت صریح non-repeatable و محافظت‌شده تعریف شود.
- پیش/پس از اجرا row counts، totals و checksumهای منطقی مقایسه شوند.

### مرحله 5 — آزمون و پذیرش
- تست Migration از دیتابیس خالی و نسخه قبلی.
- تست rollback/restore روی Sandbox.
- مقایسه مانده و تراز قبل/بعد.
- تطبیق تعداد FinancialDocument، Journal، JournalLine، InvoiceLine، Allocation، Attachment و Event.
- آزمون ردیف فاکتور بدون Item (باید رد شود)، Item غیرفعال برای سند جدید (رد)، Item کالا و خدمت (پذیرش)، و نمایش تاریخی Item غیرفعال.
- آزمون Branch A نتواند اسناد، گزارش‌ها، چاپ، پیوست‌ها و رویدادهای Branch B را با ID دست‌کاری‌شده بخواند یا تغییر دهد.
- آزمون گزارش تجمیعی فقط با مجوز شرکت.
- آزمون SQLite و PostgreSQL؛ concurrency و constraints حساس روی PostgreSQL.

## 9. گیت‌های ممنوعیت و خروجی مورد انتظار

تا تکمیل موارد زیر هیچ Migration عملیاتی یا پیاده‌سازی RBAC نهایی انجام نشود:
1. ممیزی تکمیلی تمام Viewها، Queryها، export/print/report/closing/reconciliation/search و URLها.
2. data profiling واقعی روی clone Sandbox.
3. تصمیم‌های باز محصول که بر دامنه اسناد و تسویه اثر می‌گذارند.
4. طرح دقیق constraints و migration dependency.
5. آزمون‌های منفی cross-branch و restore.

این سند مجوز تغییر Production/VPS، اجرای Migration عملیاتی، حذف داده، ادغام Company یا تغییر کد اجرایی نیست.

## 10. موارد نیازمند تصمیم محصول

این موارد را از مواردی که قبلاً تصویب شده‌اند جدا نگه دارید:
- آیا تسویه فاکتور یک شعبه با دریافت/پرداخت شعبه دیگر مجاز است؟ رفتار فعلی سرویس cross-branch را رد می‌کند.
- آیا Item type دقیقاً فقط دو مقدار کالا/خدمت دارد یا دسته‌های بیشتری لازم است؟
- آیا موبایل/ایمیل Party یا سایر مشخصات اطلاعات پایه باید یکتا باشند؟ در این سند فرض جدیدی اعمال نشده است.
- نقش‌های دارای مجوز گزارش تجمیعی شرکت کدام‌اند؟
- سیاست شماره‌گذاری اسناد بین شعب: شماره یکتا در کل شرکت یا شماره مستقل هر شعبه؟ مدل فعلی FinancialDocument قید یکتایی (kind, number) دارد و NumberCounter فعلی scope پیش‌فرض خالی است؛ این موضوع باید با نیاز محصول تطبیق داده شود.

## 11. چک‌لیست تکمیل audit بعدی

- [ ] تمام Viewهای باقی‌مانده در accounting بررسی خط‌به‌خط شوند.
- [ ] همه QuerySetها و managerها از نظر scope خواندن/نوشتن بررسی شوند.
- [ ] مسیرهای search، export، print، report center، close, reconciliation و aging پوشش داده شوند.
- [ ] همه فرم‌ها، ModelChoiceFieldها و endpointهای POST از نظر branch tampering بررسی شوند.
- [ ] تمام سرویس‌های create/update/void/correction/settlement از نظر actor و transaction بررسی شوند.
- [ ] تمام مسیرهای فایل و storage از نظر authorization بررسی شوند.
- [ ] CI PR مستقل اجرا و نتایج ثبت شود.
- [ ] هیچ کد اجرایی در این PR تغییر نکند.


## 12. یافته‌های تکمیلی Viewها و مسیرهای گزارش/مدیریت

در دور تکمیلی، فایل‌های زیر نیز از main بررسی شدند:
`revision_views.py`, `closing_views.py`, `center_views.py`, `report_print.py`, `reconciliation_view.py`, `aging_view.py`, `default_views.py`, `journal_composer.py`, `master_delete.py`, `setup_views.py`.

| مسیر | یافته تکمیلی | اقدام |
|---|---|---|
| `revision_views.journal_edit` | Journal با pk عمومی دریافت می‌شود؛ فرم Branch عمومی است؛ actor ثابت | scoped lookup و مجوز و actor معتبر |
| `revision_views.document_void` | نوع سند محدود شده، اما هدف با pk دریافت می‌شود | scoped lookup، مجوز ابطال و ثبت actor |
| `revision_views.settlement_add` | فرم Allocation به Branch/Year/Party پرداخت محدود می‌شود؛ خود Payment با pk عمومی دریافت می‌شود | ابتدا Payment scoped شود؛ قاعده cross-branch فعلی حفظ شود |
| `revision_views.operation_edit` | FinancialDocument با pk عمومی؛ فرم عمومی | scoped lookup و جلوگیری از branch tampering |
| `closing_views.close` | FiscalYear/FiscalPeriod با pk عمومی و actor ثابت؛ درخواست POST بدون محافظ مجوز مشاهده‌شده | مجوز مستقل بستن دوره/سال و audit actor |
| `center_views.CenterForm` | Branch اختیاری و querysets عمومی؛ گزارش‌های trial/journal/ledger/party/treasury و اسناد | دامنه از context سرور؛ تجمیع شرکت با مجوز مجزا |
| `report_print.print_center` | همان run_report و فیلتر اختیاری Branch در مسیر چاپ | چاپ باید دقیقاً همان authorization گزارش را اعمال کند |
| `reconciliation_view` | تمام سال‌ها را در فرم/لیست می‌دهد و reconcile(year) بدون Branch scope اجرا می‌شود | دامنه reconciliation مشخص و مجوزدار |
| `aging_view` | Branch اختیاری و Party عمومی؛ invoice_balances با Branch خالی | aging نیز ممکن است داده تجمیعی افشا کند؛ scope اجباری |
| `default_views.posting_settings` | Company.objects.first و get_or_create؛ actor ثابت | invariant تک‌شرکتی، مجوز تغییر و actor معتبر |
| `default_views.chart_install` | نصب کدینگ از POST؛ محافظ مجوز در View مشاهده نشد | مجوز مدیریتی و idempotency/transaction بررسی شود |
| `journal_composer.compose` | Journal با pk عمومی؛ Branch و سال و دوره از فرم عمومی | scoped lookup و محدودیت Branch/period |
| `master_delete.confirm_delete` | رکورد کاتالوگ با pk عمومی؛ حذف فیزیکی بعضی داده‌های پایه | authorization، scope کاتالوگ و سیاست غیرفعال‌سازی |
| `setup_views.setup_checklist` | وضعیت setup شرکت/شعبه/سال/حساب را از داده عمومی می‌خواند | فقط برای نقش مجاز؛ اطلاعات حساس پیکربندی افشا نشود |

### یافته مهم درباره حذف اطلاعات پایه
`master_delete.delete_unused` برای برخی موجودیت‌ها حذف فیزیکی را مجاز می‌داند و برای Detail و Account کنترل سابقه دارد؛ اما سیاست یکپارچه‌ای برای Item، Unit، Party و همه داده‌های پایه مشاهده نشد. پیش از داده واقعی باید سیاست «غیرفعال‌سازی به‌جای حذف» برای هر master data تصویب و آزمون شود. Item دارای InvoiceLine باید به دلیل PROTECT حذف‌پذیر نباشد؛ Item استفاده‌نشده نیز بهتر است به‌جای حذف فیزیکی غیرفعال شود تا کدها/ارجاعات و audit پایدار بمانند.

### یافته درباره مسیرهای POST و HTTP method
برخی عملیات تغییردهنده مانند closing، catalog edit/delete، attachment_add و chart_install در Viewها با POST branch می‌شوند، اما در فایل‌های بررسی‌شده decorator/authorization سراسری یا کنترل دسترسی قابل اتکا مشاهده نشد. همه مسیرهای تغییر باید POST-only باشند، CSRF فعال داشته باشند و مجوز عملیاتی را در سرور enforce کنند. این گزارش جایگزین بررسی تنظیمات middleware و CSRF در کل پروژه نیست.

## 13. تکمیل پوشش ممیزی و مواردی که هنوز باید با اجرای تست اثبات شوند

- [x] مدل‌ها، روابط اصلی، قیود و کلیدهای خارجی
- [x] Queryهای اصلی داشبورد، دفتر، اسناد، جزئیات و گزارش مالی
- [x] فرم‌های عملیات و فاکتور، کاتالوگ و composer سند دستی
- [x] سرویس‌های ثبت، ثبت سند، اصلاح، ابطال، تسویه، پیوست و تنظیمات پیش‌فرض
- [x] مسیرهای چاپ، مرکز گزارش، تطبیق، aging، بستن دوره، حذف master data و setup
- [ ] اجرای آزمون‌های IDOR/cross-branch روی endpointها (هنوز اجرا نشده)
- [ ] اجرای data profiling روی clone Sandbox (هنوز اجرا نشده)
- [ ] آزمون Migration و Backfill و rollback (هنوز طراحی اجرایی/اجرا نشده)
- [ ] آزمون‌های SQLite/PostgreSQL برای اصلاحات آینده

تکمیل بررسی ایستا به معنی رفع نقص نیست. تمام یافته‌های امنیتی و scope در وضعیت باز باقی می‌مانند تا اصلاح و با تست منفی اثبات شوند.


## 14. موجودی واقعی Migrationها، تست‌ها و ابزارهای داده در main

در بررسی ساختار کامل Git tree شاخه main با commit مبنای سند، موارد زیر تأیید شد:

### 14.1 Migrationهای موجود
در `accounting/migrations` ده migration شماره‌دار وجود دارد:
- `0001_initial.py`
- `0002_account_category.py`
- `0003_financialdocument_header_discount_and_more.py`
- `0004_account_is_treasury.py`
- `0005_journal_entry_kind_and_more.py`
- `0006_postingdefaults.py`
- `0007_appearancepreference.py`
- `0008_appearancepreference_density_and_more.py`
- `0009_alter_detail_code.py`
- `0010_editingpreference.py`

این فهرست فقط وضعیت migration files در Git است؛ از آن نمی‌توان نتیجه گرفت همه migrationها روی دیتابیس مشخصی اجرا شده‌اند یا schema دیتابیس با main یکسان است. برای اثبات باید `showmigrations` و introspection روی clone Sandbox انجام شود.

### 14.2 تست‌های موجود
در پوشه accounting دست‌کم این فایل‌های تست ثبت شده‌اند:
`test_acceptance.py`, `test_aging.py`, `test_appearance.py`, `test_center.py`, `test_chart_codes.py`, `test_chart_lifecycle.py`, `test_closing.py`, `test_composer.py`, `test_defaults.py`, `test_integration.py`, `test_invoices.py`, `test_iteration2.py`, `test_localization.py`, `test_master.py`, `test_operations.py`, `test_personal_settings.py`, `test_postgres_concurrency.py`, `test_print.py`, `test_reconciliation.py`, `test_report_print.py`, `test_revisions.py`, `test_setup.py`, `test_web.py`, `tests.py`.

وجود این فایل‌ها به معنی پوشش آزمون‌های امنیتی branch isolation نیست. باید محتوای تست‌ها بررسی شود و تست‌های منفی دست‌کاری شناسه، cross-branch، پیوست و گزارش تجمیعی به‌طور مشخص اضافه شوند. هیچ تستی در این مرحله اجرا نشده است.

### 14.3 مدیریت داده آزمایشی
در `accounting/management/commands` فقط `seed_demo.py` و `set_edit_days.py` به‌علاوه init دیده شد. در وضعیت فعلی فرمان مستقل profile/audit یا reset demo data در این مسیر مشاهده نشد. پیش از ساخت ابزار جدید باید seed_demo.py از نظر idempotency، محدودیت محیط و side effect بررسی شود.

### 14.4 CI
در Git tree شاخه main فایل workflow زیر `.github/workflows` مشاهده نشد. برای head فعلی PR4 نیز GitHub Actions run با event مربوط به pull_request برنگرداند و combined commit status خالی بود. بنابراین وضعیت صحیح **CI تعریف/گزارش نشده** است، نه اینکه CI موفق شده باشد. طراحی و افزودن CI باید در یک PR مستقل با اجرای SQLite و PostgreSQL و تست‌های واقعی انجام شود.

## 15. گام بعدی مجاز برای Data Profiling

در حال حاضر دسترسی تأییدشده به clone Sandbox یا خروجی دیتابیس در این مکالمه وجود ندارد؛ بنابراین هیچ عددی درباره Company، Branch، InvoiceLine، Item، Journal یا Allocation اعلام نمی‌شود و هیچ اتصال به VPS/Production انجام نمی‌شود.

برای ادامه سریع و بدون ریسک، مسیر مناسب این است:
1. ساخت یک snapshot/clone از دیتابیس Sandbox موجود (نه Production) توسط محیطی که به آن دسترسی دارد.
2. اجرای گزارش فقط‌خواندنی روی clone: تعداد جداول/رکوردها، showmigrations، foreign-key integrity و queryهای profiling مندرج در بخش 8.
3. ذخیره خروجی بدون داده شخصی/محرمانه در artifact امن؛ در گزارش GitHub فقط آمار تجمیعی و موارد مغایرت بدون اطلاعات هویتی ثبت شود.
4. بررسی seed_demo.py و مقایسه داده تولیدشده با مدل فعلی؛ اجرای seed/reset تا زمان بررسی کد و تأیید محیط انجام نشود.

**توقف ایمنی:** تا فراهم شدن clone Sandbox و احراز هویت محیط، data profiling واقعی ممکن نیست. این مانع را با حدس یا اجرای دستور روی VPS جایگزین نکنید.


## 16. ممیزی تکمیلی تست‌ها، تنظیمات و فرمان‌های مدیریتی

این بخش بر اساس خواندن فایل‌های واقعی شاخه `main` در تاریخ 2026-12-31 افزوده شده است. هیچ تستی اجرا نشده و هیچ دیتابیسی به این ممیزی متصل نشده است.

### 16.1 آزمون‌های وب و کنترل دسترسی

- `accounting/test_web.py` برای مسیرهای `dashboard`، `journals`، `operations`، `trial_balance`، `operation_create` و `journal_create` بدون login، پاسخ HTTP 200 را انتظار دارد.
- `dms_preview/urls.py` تمام `accounting.urls` را در ریشه include می‌کند و در `accounting/urls.py` مسیرهای مشاهده، ایجاد، ویرایش، حذف، چاپ، گزارش، پیوست، تطبیق و بستن دوره ثبت شده‌اند.
- `dms_preview/base.py`، `AuthenticationMiddleware` را فعال می‌کند؛ اما وجود middleware به‌تنهایی endpoint را محافظت نمی‌کند. تست وب فعلی دست‌کم عمومی بودن شش مسیر بالا را در پیکربندی تست نشان می‌دهد.
- در تست‌های خوانده‌شده، آزمون منفی احراز هویت، دست‌کاری PK، عبور از شعبه مجاز، دسترسی به پیوست سند شعبه دیگر و محدودیت گزارش تجمیعی مشاهده نشد.
- اقدام لازم: قرارداد تست وب باید تغییر کند تا درخواست ناشناس رد/هدایت شود؛ پس از طراحی context، آزمون‌های کاربر عضو شعبه A در برابر منابع شعبه B برای تمام مسیرهای detail، edit، print، report و attachment اضافه شود. تا آن زمان آزمون‌های فعلی 200 را نباید معیار پذیرش امنیتی تلقی کرد.

### 16.2 پوشش تست‌های مالی

- `test_acceptance.py` ثبت فروش/خرید، ثبت دریافت/پرداخت، تخصیص، تأیید Journal، مانده و تطبیق را در سناریوهای نمونه بررسی می‌کند.
- `test_invoices.py` توزیع تخفیف، مالیات، گرد کردن و ثبت چندردیفی فاکتور را بررسی می‌کند.
- `test_operations.py` ثبت فروش، تسویه، شماره‌گذاری و rollback در تخصیص بیش از مبلغ را پوشش می‌دهد.
- `test_revisions.py` اصلاح/ابطال، محدودیت ویرایش سند تأییدشده و جلوگیری از ابطال سند تخصیص‌خورده را بررسی می‌کند.
- `test_reconciliation.py` توانایی تشخیص مغایرت Journal را بررسی می‌کند.
- `test_aging.py` اثر دریافت تأییدنشده و تأییدشده بر مانده فاکتور را بررسی می‌کند.
- `test_postgres_concurrency.py` شماره‌گذاری هم‌زمان Journal را فقط روی PostgreSQL و با 12 عملیات موازی بررسی می‌کند.
- این تست‌ها ارزشمندند اما جایگزین آزمون‌های امنیتی و tenant/branch isolation نیستند. نتایج اجرای آن‌ها در این مرحله نامعلوم است.

### 16.3 فرمان seed_demo

- `accounting/management/commands/seed_demo.py` با `get_or_create` شرکت، شعبه، سال مالی، دوره، کدینگ، PostingDefaults، Party، Detail، Unit و Item نمونه را ایجاد می‌کند؛ از نظر الگوی ایجاد، برای داده‌های نمونه تکرارپذیری نسبی دارد.
- فرمان فقط در help به‌عنوان داده نمونه local preview معرفی شده است؛ guard صریحی برای رد اجرا در `production` یا نیاز به opt-in محیطی در کد فعلی مشاهده نشد.
- چون Django commandها با تنظیمات/اتصال فعال همان process کار می‌کنند، اجرای اشتباه این فرمان با تنظیمات Production می‌تواند داده نمونه را وارد دیتابیس عملیاتی کند.
- اقدام لازم: پیش از هر اجرای عملیاتی، command باید fail-closed باشد؛ محیط‌های غیرتوسعه/تست را رد کند و در صورت نیاز به محیط مجاز نیز opt-in صریح داشته باشد. تست باید ثابت کند در Production هیچ write انجام نمی‌شود. تا اصلاح و آزمون این guard، فرمان روی هیچ دیتابیس غیرتستی اجرا نشود.

### 16.4 باقی‌مانده مدل Warehouse در فاز اول

- کلاس `Warehouse` در `accounting/models.py` هنوز وجود دارد و به `Branch` متصل است.
- مدل Warehouse در Migration اولیه `0001_initial.py` نیز ایجاد شده است؛ بنابراین این فقط یک نام یا سند آینده‌نگر نیست و در schema تولیدشده توسط Migration اولیه جدول متناظر خواهد داشت.
- در مدل‌های خوانده‌شده، Warehouse به‌تنهایی مدل گردش موجودی، رسید، حواله، انتقال یا اتصال ردیف فاکتور به انبار ایجاد نمی‌کند؛ اما وجود آن با مرز مصوب «عدم وجود موجودیت/مدیریت انبار در فاز اول» سازگار نیست.
- اقدام لازم: در طراحی اصلاح schema پیش از ورود داده واقعی، وابستگی‌های احتمالی به Warehouse در کل مخزن جست‌وجو شود؛ سپس تصمیم حذف مدل و migration مناسب در PR اجرایی مستقل گرفته شود. این سند مجوز حذف جدول/مدل یا اجرای migration نیست. هیچ عملیات انبار به فاز اول افزوده نشود.

### 16.5 تنظیمات و وضعیت دیتابیس موجود در مخزن

- `dms_preview/base.py` تنظیمات پایه را تعریف می‌کند؛ `development.py` از SQLite فایل‌محور استفاده می‌کند؛ `test.py` از SQLite درون‌حافظه‌ای استفاده می‌کند؛ `production.py` برای Production متغیرهای secret، host، CSRF origin و PostgreSQL URL را اجباری می‌کند.
- `pg_test_settings.py` برای تست PostgreSQL نام دیتابیس را به پیشوند `test_` یا پسوند `_test` محدود کرده و علاوه بر آن `DMS_TEST_DB_ALLOW_CREATE=1` را برای مجاز شدن ساخت/حذف دیتابیس تست الزامی می‌کند. این دو گیت حفاظتی مثبت‌اند؛ بااین‌حال تست واقعی رفتارشان هنوز اجرا نشده است.
- فایل `preview.sqlite3` در شاخه main با اندازه ثبت‌شده صفر بایت است؛ بنابراین یک دیتابیس SQLite قابل استفاده یا منبع داده برای profiling محسوب نمی‌شود.
- در این بررسی، هیچ Backup یا snapshot دیتابیس غیرخالی در GitHub شناسایی نشد. در نتیجه profiling رکوردهای واقعی، بررسی migrationهای اعمال‌شده و شمارش داده‌ها از روی مخزن ممکن نیست؛ فقط schema و رفتار کد قابل ممیزی ایستا هستند.
- فایل `.env.example` صرفاً نمونه تنظیمات است و صریحاً می‌گوید فایل env به‌طور خودکار load نمی‌شود. مقادیر Production باید خارج از Git و در secret manager/process environment تأمین شوند.

### 16.6 نتیجه و گیت‌های جدید

1. تست وب فعلی با انتظار 200 برای درخواست ناشناس، پیش از طراحی و پیاده‌سازی کنترل دسترسی باید بازطراحی شود.
2. آزمون‌های مالی فعلی برای منطق حسابداری مفیدند، اما پوشش امنیت شعبه‌ای را اثبات نمی‌کنند.
3. `seed_demo` تا افزودن guard محیطی و تست منفی نباید در Production یا هر دیتابیس غیرتستی اجرا شود.
4. مدل و جدول `Warehouse` با مرز فاز اول ناسازگارند و باید در برنامه اصلاح schema تعیین تکلیف شوند؛ هیچ قابلیت انبارداری به فاز اول افزوده نمی‌شود.
5. فایل دیتابیس صفر بایتی موجود در مخزن، جایگزین clone/backup نیست. هیچ Data Profiling واقعی و هیچ ادعایی درباره محتوای رکوردهای دیتابیس از این ممیزی حاصل نشده است.
6. هیچ تست، migration، seed command یا عملیات دیتابیسی در این دور اجرا نشده است.


## 17. شواهد دقیق‌تر تست وب و ارجاعات Warehouse

این بخش پس از بازخوانی مستقیم فایل‌های تست و URLconf شاخه main افزوده شد.

### 17.1 تست‌های وب فعلی عملاً ناشناس‌اند

- `accounting/test_web.py` یک TestCase دارد که شش مسیر `dashboard`، `journals`، `operations`، `trial_balance`، `operation_create` و `journal_create` را بدون فراخوانی `force_login` یا `login` باز می‌کند و برای همه HTTP 200 می‌خواهد.
- `accounting/test_integration.py` نیز بدون login، POST به `journal_create` و `operation_create` انجام می‌دهد و انتظار redirect موفق دارد؛ سپس صفحه مقصد را بدون login با 200 می‌خواند.
- `accounting/test_print.py` نیز بدون login، صفحه چاپ Journal را با PK مستقیم درخواست می‌کند و محتوای سند را assert می‌کند.
- `accounting/test_center.py` و `test_setup.py` صفحات گزارش مرکز و setup را بدون login درخواست می‌کنند و محتوای داخلی آن‌ها را assert می‌کنند.
- `dms_preview/base.py` مقدار `LOGIN_URL = "/accounts/login/"` دارد، اما `dms_preview/urls.py` فقط `accounting.urls` را در ریشه include می‌کند و route مربوط به `accounts/login/` در URLconf ریشه دیده نمی‌شود. بنابراین مسیر ورود مورد انتظار تنظیمات با URLهای root فعلی هم‌تراز نیست؛ باید در طراحی هویت، مسیر login و رفتار redirect/401/403 صریحاً تعریف و تست شود.
- وجود `AuthenticationMiddleware` و `CsrfViewMiddleware` در middleware به معنی الزام login یا permission نیست. تست‌های بالا نشان می‌دهند تست فعلی عمداً یا عملاً صفحات را در حالت ناشناس می‌پذیرد.

**اقدام لازم:** این تست‌ها پس از طراحی authentication باید بازنویسی شوند: ناشناس برای صفحات خصوصی redirect/401 بگیرد؛ کاربر authenticated بدون permission پاسخ 403 بگیرد؛ و کاربر عضو شعبه A نتواند با تغییر PK به سند، Journal، گزارش، چاپ یا Attachment شعبه B دسترسی یابد. تست‌های create/update/delete نیز باید branch tampering و CSRF را پوشش دهند.

### 17.2 تست‌های مالی موجود در برابر تست امنیتی

- تست‌های `test_acceptance.py`، `test_invoices.py`، `test_operations.py`، `test_revisions.py`، `test_reconciliation.py`، `test_aging.py` و `test_closing.py` سناریوهای محاسبات، ثبت، تخصیص، اصلاح/ابطال و بستن دوره را می‌آزمایند.
- این تست‌ها عمدتاً سرویس‌ها را مستقیماً صدا می‌زنند یا از Django test client ناشناس استفاده می‌کنند؛ هیچ‌کدام به‌تنهایی اثبات نمی‌کنند authorization در مرز HTTP و scope شعبه اعمال می‌شود.
- `test_postgres_concurrency.py` شماره‌گذاری هم‌زمان را با PostgreSQL می‌آزماید، اما آزمون امنیتی یا cross-branch نیست.

### 17.3 Warehouse: ماهیت و سطح استفاده مشاهده‌شده

- مدل `Warehouse` فقط دارای `branch`، `name` و `active` است؛ در Migration اولیه نیز جدول آن ساخته می‌شود.
- در ساختار Git، فایل/ماژول مستقلی با نام warehouse، inventory یا stock مشاهده نشد و در URLconf بررسی‌شده نیز endpoint انبارداری وجود ندارد.
- در فایل‌های مدل، URL، تست و سرویس‌هایی که در این دور بازخوانی شدند، گردش موجودی، رسید، حواله، انتقال، یا اتصال Warehouse به InvoiceLine مشاهده نشد.
- این شواهد با این برداشت سازگارند که Warehouse فعلی یک موجودیت کم‌استفاده/باقی‌مانده است، نه یک ماژول انبارداری کامل؛ با این حال پیش از حذف آن باید جست‌وجوی مرجع نماد در کل سورس و بررسی تمام migrationها/fixtureها و هر داده موجود انجام شود.
- حذف جدول از دیتابیس احتمالی، حذف migration تاریخی یا پاک‌سازی داده در این PR مجاز یا پیشنهاد اجرایی نشده است. تصمیم نهایی باید در PR اصلاح schema مستقل و پس از بررسی وابستگی‌ها اتخاذ شود.

### 17.4 فرمان‌های مدیریتی داده‌نویس

- علاوه بر `seed_demo`، فرمان `set_edit_days` نیز سرویس `set_edit_days` را اجرا می‌کند که `EditingPreference` را با `get_or_create` ایجاد/به‌روزرسانی و `DocumentEvent` ثبت می‌کند.
- در خود Command، guard محیطی یا opt-in صریح برای جلوگیری از اجرای ناخواسته در Production مشاهده نشد.
- هر دو فرمان باید در ماتریس فرمان‌های مدیریتی قرار گیرند؛ برای فرمان‌های صرفاً local-preview، سیاست fail-closed و تست محیط Production لازم است. فرمانی که واقعاً در Production نیاز عملیاتی دارد باید به‌جای مسدودسازی کور، مجوز/تأیید و audit روشن داشته باشد.
- هیچ‌یک از این فرمان‌ها در این ممیزی اجرا نشده‌اند.

### 17.5 موارد اجرایی جدید

1. تعریف route واقعی login/logout و تطبیق آن با `LOGIN_URL`.
2. بازنویسی تست‌های ناشناس فعلی به تست‌های صریح authentication/authorization.
3. افزودن ماتریس تست HTTP برای detail/edit/void/settlement/print/report/attachment/closing/catalog/setup.
4. audit نماد `Warehouse` در کل سورس و داده قبل از تصمیم schema.
5. افزودن environment guard و تست منفی به `seed_demo` و `set_edit_days`.


## 18. ممیزی تکمیلی Identity و تنظیمات Production

### 18.1 آنچه از Identity واقعاً در main وجود دارد

- اپ `identity` در `INSTALLED_APPS` ثبت شده و `AUTH_USER_MODEL = "identity.User"` است؛ بنابراین مدل کاربر سفارشی از همین حالا بخشی از schema پایه پروژه است.
- مدل `identity.User` از `AbstractBaseUser` و `PermissionsMixin` مشتق شده و username نرمال‌شده و case-insensitive، موبایل اختیاری با قالب E.164، email و پرچم‌های فنی staff/superuser دارد.
- `UserManager` ساخت کاربر عادی را از اعطای staff/superuser جدا می‌کند؛ این یک کنترل مثبت است. قید یکتایی username با Lower و قید یکتایی موبایل غیرخالی در migration نیز تعریف شده‌اند.
- یک migration اولیه برای User و یک فایل تست `identity/tests/test_user.py` وجود دارد. تست‌ها normalization، یکتایی username، lookup بدون حساسیت به بزرگی/کوچکی، رد username نامعتبر، محدودیت staff در create_user، superuser و قالب موبایل را پوشش می‌دهند.
- در دایرکتوری identity فعلی، فایل‌های `urls.py` و `views.py` وجود ندارند؛ فهرست فایل‌ها شامل مدل، manager، migration و تست مدل کاربر است.
- در مدل User مشاهده‌شده، عضویت Organization/Branch، نقش کسب‌وکاری، permission اختصاصی DMS، انتخاب شعبه فعال، session lifecycle یا OTP تعریف نشده است. `PermissionsMixin` فقط امکانات عمومی permission/group جنگو را فراهم می‌کند و به‌تنهایی RBAC شعبه‌ای موردنیاز محصول را پیاده نمی‌کند.

### 18.2 پیامد برای مسیر ورود

- `LOGIN_URL` و `LOGOUT_REDIRECT_URL` هر دو به `/accounts/login/` اشاره می‌کنند.
- URLconf ریشه فعلی فقط `accounting.urls` را include می‌کند و هیچ route ورود/خروج identity در آن ثبت نشده است.
- بنابراین مدل پایه کاربر موجود است، اما جریان HTTP ورود/خروج و مسیرهای مدیریت هویت هنوز در این شاخه قابل مشاهده نیستند. این نتیجه دقیق‌تر از تعبیر «اپ Identity وجود ندارد» است: **اپ و مدل User وجود دارند، ولی لایه endpoint و عضویت/دسترسی شعبه‌ای هنوز در فایل‌های فعلی پیاده نشده‌اند.**
- پیش از تغییر تست‌های وب، باید قرارداد ورود/خروج، redirect، پاسخ API، بازیابی/تغییر رمز و نشست فعال طراحی شود. سپس تمام endpointهای حسابداری به‌صورت deny-by-default محافظت شوند.

### 18.3 تنظیمات Production و Reverse Proxy

- `production.py` در نبود هر یک از `DMS_SECRET_KEY`، `DMS_ALLOWED_HOSTS`، `DMS_CSRF_TRUSTED_ORIGINS` و `DMS_DATABASE_URL` fail-closed می‌کند؛ DEBUG خاموش است؛ کلید کمتر از 50 کاراکتر، wildcard در ALLOWED_HOSTS و origin غیر HTTPS رد می‌شوند.
- دیتابیس Production فقط PostgreSQL URL می‌پذیرد و SSL mode پیش‌فرض `require` است. Session و CSRF cookie امن و `SECURE_SSL_REDIRECT` فعال‌اند.
- در `base.py`، اعتماد به `X-Forwarded-Proto` فقط با `DMS_TRUST_X_FORWARDED_PROTO=1` فعال می‌شود و به‌صورت پیش‌فرض خاموش است. اگر TLS در reverse proxy خاتمه یابد، deployment باید فقط در صورتی این گزینه را فعال کند که proxy مورد اعتماد header را بازنویسی/پاک‌سازی کند؛ در غیر این صورت تشخیص HTTPS و redirect باید در محیط واقعی آزمون شود.
- HSTS به‌صورت پیش‌فرض صفر است و از طریق `DMS_HSTS_SECONDS` تنظیم می‌شود. فعال‌سازی HSTS و includeSubDomains/preload باید پس از تأیید دامنه‌ها و رفتار HTTPS انجام شود، نه به‌صورت حدسی.
- تنظیمات مثبت فوق به معنی امن بودن کل سامانه نیست؛ نبود endpoint احراز هویت و نبود authorization در Viewها همچنان مانع اصلی است.

### 18.4 گیت‌های جدید Identity

1. حفظ `AUTH_USER_MODEL` فعلی؛ تغییر User model پس از ایجاد داده عملیاتی می‌تواند migration پرریسک ایجاد کند.
2. طراحی عضویت کاربر در شرکت/شعبه، نقش‌ها و permissionها به‌صورت مستقل از `is_staff` و `is_superuser`.
3. تعریف endpointهای ورود/خروج و مسیرهای واقعی login/logout پیش از تغییر تست‌های وب.
4. تعریف session lifecycle، انقضای نشست و سیاست نشست هم‌زمان؛ این موارد در مدل فعلی User دیده نشدند.
5. افزودن تست‌های HTTP برای anonymous/authenticated/unauthorized و تست‌های cross-branch.
6. افزودن تست تنظیمات production پشت reverse proxy با header مورد اعتماد و بدون آن؛ بدون دسترسی یا تغییر VPS.
