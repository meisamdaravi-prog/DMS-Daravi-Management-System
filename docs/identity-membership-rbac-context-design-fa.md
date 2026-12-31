# طراحی هویت، عضویت، نقش و Active Context در DMS Phase 1

وضعیت: **پیشنهاد معماری برای بازبینی؛ هنوز پیاده‌سازی یا تصویب نهایی schema نیست.**

مبنای بررسی: شاخه `main` در commit `1e6344dcb9980a23e1b76eb8f0a2e99cdca2fc4ee0940643a4229365b6c2af0e` و تصمیم‌های مصوب مالک محصول تا 2026-12-31.

## 1. هدف و اصول غیرقابل‌نقض

این طراحی لایه هویت و دسترسی سامانه تک‌شرکتی/چندشعبه‌ای را آماده می‌کند، بدون آنکه مدل کاربر فعلی یا هسته حسابداری بی‌دلیل بازنویسی شود.

1. هویت شخصی، عضویت شرکت، عضویت شعبه، نقش و مجوز مفاهیم جدا هستند.
2. احراز هویت به‌تنهایی مجوز کسب‌وکاری ایجاد نمی‌کند.
3. عضویت فعال به‌تنهایی اجازه عملیات مالی نمی‌دهد؛ Permission لازم است.
4. همه کنترل‌ها در سمت سرور و در Service/Query layer اجرا می‌شوند؛ پنهان‌کردن UI کنترل امنیتی نیست.
5. دسترسی به هر سند از شعبه واقعی همان سند مشتق می‌شود، نه از branch id ارسالی کاربر.
6. دسترسی تجمیعی شرکت یک مجوز مستقل است و به‌معنی دسترسی به جزئیات اسناد همه شعب نیست.
7. نقش سفارشی فقط از کاتالوگ Permission مجاز ساخته می‌شود و سقف اختیار واگذارکننده رعایت می‌شود.
8. لغو/تعلیق کاربر یا عضویت باید در درخواست بعدی فوراً مؤثر شود.
9. حذف فیزیکی سوابق عضویت، انتساب نقش و رویدادهای حسابرسی ممنوع؛ وضعیت‌ها با revoke/suspend تغییر می‌کنند.
10. این طراحی هیچ دامنه‌ای از انبار، موجودی، رسید، حواله یا انتقال کالا به فاز اول اضافه نمی‌کند.

## 2. تطبیق با مدل‌های موجود

### 2.1 User موجود حفظ می‌شود

در `identity/models.py` مدل `User` از `AbstractBaseUser` و `PermissionsMixin` مشتق شده و شناسه ورود username نرمال‌شده دارد. فیلدهای `is_staff` و `is_active` موجودند.

- `User` هویت سراسری یک شخص در سامانه باقی می‌ماند.
- مدل User به Branch یا Role متصل مستقیم نمی‌شود.
- `is_staff` فقط برای Django admin فنی است و نقش کسب‌وکاری نیست.
- `is_superuser` و مجوزهای عمومی Django به‌تنهایی نباید دسترسی عملیاتی Accounting بدهند.
- تغییر AUTH_USER_MODEL یا جایگزینی User پیشنهاد نمی‌شود.
- email فعلی unique/verified نیست؛ mobile یکتایی مشروط دارد. دعوت نباید صرفاً بر اساس ایمیل تأییدنشده حسابی را تصاحب کند.

### 2.2 Company موجود، همان سازمان حقوقی است

در `accounting/models.py` مدل `Company` و `Branch.company` از قبل وجود دارند. تصمیم محصول یک شرکت و چند شعبه است.

بنابراین پیشنهاد نمی‌شود مدل موازی `Organization` ایجاد کنیم. نام مدل عضویت در کد `CompanyMembership` خواهد بود؛ از نظر مفهومی همان عضویت سازمانی است، اما مستقیماً به Company فعلی متصل می‌شود. این کار از دو منبع حقیقت برای شرکت جلوگیری می‌کند.

قید تک‌شرکتی باید در schema و سرویس ایجاد/مدیریت شرکت enforce شود؛ اتکا به اینکه «فعلاً فقط یک رکورد داریم» کافی نیست. پیش از Migration باید تعداد Companyهای موجود بررسی شود. طراحی جزئی قید singleton و backfill در طرح Migration جداگانه تثبیت می‌شود.

### 2.3 داده‌های پایه مشترک می‌مانند

Account، Detail، Party، Unit و Item به CompanyMembership یا BranchMembership متصل نمی‌شوند. آن‌ها کاتالوگ مشترک همان شرکت‌اند. این طراحی فیلد company_id یا branch_id تکراری به این مدل‌ها اضافه نمی‌کند.

## 3. مدل‌های پیشنهادی

### 3.1 CompanyMembership

عضویت یک User در Company.

فیلدهای پیشنهادی:

| فیلد | نوع مفهومی | توضیح |
|---|---|---|
| user | FK → identity.User | شخص عضو |
| company | FK → accounting.Company | شرکت |
| status | enum | active / suspended / revoked |
| joined_at | datetime nullable | زمان فعال‌شدن |
| revoked_at | datetime nullable | زمان لغو |
| revoked_by | FK → User nullable | عامل لغو |
| created_at / updated_at | datetime | زمان‌ها |

قواعد و قیود:

- UniqueConstraint روی `(user, company)`.
- عضویت revoked دوباره فعال می‌شود یا رکورد جدید ساخته می‌شود؟ پیشنهاد: همان رکورد با رویداد ممیزی و چرخه وضعیت کنترل‌شده دوباره فعال شود؛ تاریخچه تغییرات در AuditEvent مستقل باقی بماند.
- status=active شرط لازم برای هر دسترسی شرکت/شعبه است.
- غیرفعال بودن User بر تمام عضویت‌ها اولویت دارد.
- هیچ Role مستقیمی روی این مدل ذخیره نمی‌شود.

### 3.2 BranchMembership

عضویت کاربر در یک شعبه، وابسته به عضویت شرکت.

فیلدهای پیشنهادی:

| فیلد | نوع مفهومی | توضیح |
|---|---|---|
| company_membership | FK → CompanyMembership | عضویت والد |
| branch | FK → accounting.Branch | شعبه |
| status | enum | active / suspended / revoked |
| joined_at | datetime nullable | زمان فعال‌شدن |
| revoked_at / revoked_by | زمان و عامل لغو | ثبت لغو |
| created_at / updated_at | datetime | زمان‌ها |

قواعد:

- UniqueConstraint روی `(company_membership, branch)`.
- Branch باید متعلق به همان CompanyMembership.company باشد؛ این تطابق در سرویس و در صورت امکان با constraint مناسب DB تضمین شود.
- برای عملیات شعبه‌ای، هم CompanyMembership فعال و هم BranchMembership فعال و هم Branch.active لازم‌اند.
- لغو CompanyMembership دسترسی مؤثر تمام BranchMembershipهای زیرمجموعه را فوراً قطع می‌کند؛ لازم نیست برای امنیت منتظر پاک‌سازی فرزندها بمانیم.
- BranchMembership هیچ نقشی را به‌صورت ضمنی ایجاد نمی‌کند.

### 3.3 MembershipInvitation

دعوت از یک شخص برای پیوستن به شرکت یا شعبه. دعوت از عضویت و نقش جداست.

فیلدهای پیشنهادی:

| فیلد | توضیح |
|---|---|
| company | شرکت مقصد |
| branch | nullable؛ خالی یعنی دعوت سطح شرکت، پر یعنی دعوت شعبه |
| identifier_type | email یا mobile |
| identifier_normalized | شناسه نرمال‌شده دعوت‌شونده |
| token_digest | فقط hash توکن؛ توکن خام ذخیره نشود |
| invited_by | User/عضویت دعوت‌کننده |
| expires_at | انقضا |
| accepted_at | زمان پذیرش |
| revoked_at | لغو دعوت |
| created_at | زمان ایجاد |

قواعد:

- توکن تصادفی قوی، یک‌بارمصرف، hash‌شده و دارای انقضا باشد.
- دعوت‌کننده باید `membership.invite` در scope مقصد داشته باشد.
- دعوت شعبه‌ای فقط BranchMembership همان شعبه را ایجاد می‌کند؛ دعوت به‌خودی‌خود Role نمی‌دهد.
- دعوت‌نامه باید پیش از پذیرش به مالکیت واقعی email/mobile تأییدشده متصل شود؛ صرف واردکردن ایمیل/موبایل در فرم کافی نیست.
- پذیرش دعوت idempotent و transaction-safe باشد.
- لغو دعوت پیش از پذیرش ممکن باشد.
- Rate limit، جلوگیری از enumeration و پیام‌های پاسخ غیر افشاگرانه لازم است.
- دعوت شعبه‌ای برای کاربری که هنوز CompanyMembership ندارد، هنگام پذیرش ابتدا CompanyMembership و سپس BranchMembership می‌سازد؛ هر دو در یک تراکنش.

### 3.4 Permission

کاتالوگ مرکزی و کنترل‌شده مجوزهای سامانه.

فیلدهای پیشنهادی:

| فیلد | توضیح |
|---|---|
| code | شناسه یکتا مانند `invoice.sales.create` |
| name | عنوان نمایشی |
| scope | company / branch / personal |
| description | توضیح دقیق اثر مجوز |
| is_assignable | آیا در نقش سفارشی قابل انتخاب است؟ |
| is_active | فعال بودن در نسخه جاری کاتالوگ |

قواعد:

- Permissionها از طریق migration/کد نسخه‌بندی‌شده seed می‌شوند، نه اینکه مدیر عادی بتواند مجوز جدید بسازد.
- حذف فیزیکی Permission استفاده‌شده ممنوع؛ deprecate/inactive شود.
- مجوزهای حساس مانند واگذاری نقش، مدیریت نقش، دسترسی تجمیعی، تنظیمات امنیتی و عملیات سیستمی می‌توانند `is_assignable=False` داشته باشند.
- Scope هر Permission ثابت و سمت سرور تعیین می‌شود؛ client نمی‌تواند scope را انتخاب کند.

### 3.5 Role

نقش، مجموعه‌ای از Permissionها در دامنه شرکت است.

فیلدهای پیشنهادی:

| فیلد | توضیح |
|---|---|
| company | FK → Company |
| code | شناسه نقش |
| name | عنوان |
| scope | company یا branch |
| is_system | نقش پایه/سیستمی و غیرقابل ویرایش |
| is_active | وضعیت |
| created_by | سازنده نقش سفارشی |
| created_at / updated_at | زمان‌ها |

قواعد:

- UniqueConstraint روی `(company, code)`.
- نقش سفارشی فقط توسط دارنده مجوز مدیریت نقش ساخته/ویرایش/غیرفعال می‌شود.
- Role سفارشی فقط Permissionهای فعال و `is_assignable=True) را می‌پذیرد.
- Permissionهای company-scope فقط در نقش company-scope و Permissionهای branch-scope فقط در نقش branch-scope قرار می‌گیرند؛ این سازگاری باید در سرویس و تست enforce شود.
- نقش سیستمی قابل حذف یا تغییر Permissionهای پایه نیست؛ تغییرات نقش‌های سیستمی فقط با تغییر کد و migration کنترل‌شده.
- غیرفعال‌کردن Role باید انتساب‌های مؤثر آن را بی‌اعتبار کند، بدون حذف تاریخچه.

### 3.6 RolePermission

رابط چندبه‌چند Role و Permission با قید یکتایی `(role, permission)`.

- ایجاد/حذف رابطه فقط از مسیر Role Management مجاز است.
- در هر تغییر، actor، مقدار قبل/بعد و زمان در AuditEvent ثبت شود.
- role.scope با permission.scope سازگار باشد.

### 3.7 RoleAssignment

انتساب یک Role به یک کاربر در scope شرکت یا شعبه.

فیلدهای پیشنهادی:

| فیلد | توضیح |
|---|---|
| company_membership | عضویت شرکت کاربر |
| branch_membership | nullable؛ برای نقش شعبه‌ای اجباری |
| role | نقش |
| assigned_by | User/عضویت واگذارکننده |
| assigned_at | زمان واگذاری |
| revoked_by / revoked_at | لغو انتساب |

قواعد:

- نقش company-scope: branch_membership خالی.
- نقش branch-scope: branch_membership اجباری و متعلق به همان company_membership.
- یکتایی انتساب فعال معادل `(membership, scope target, role)`؛ برای سوابق لغوشده از conditional unique constraint استفاده شود.
- RoleAssignment بدون عضویت فعال، مجوز مؤثر ایجاد نمی‌کند.
- انتساب نقش به خود، افزایش سطح دسترسی از مسیر واگذاری، و تغییر هم‌زمان role و assignment برای دور زدن سقف اختیارات ممنوع است.
- تغییر نقش/انتساب باید AuditEvent داشته باشد.
- نقش به‌صورت ضمنی از عضویت یا عنوان BranchManager نتیجه نمی‌شود.

## 4. نقش‌های پایه و تصمیم‌های مصوب

نام‌های زیر baseline پیشنهادی‌اند و grant دقیق هر کدام تا تصویب ماتریس نهایی باز می‌ماند:

- `company_admin`
- `branch_manager`
- `accountant`
- `sales_operator`
- `treasury_operator`
- `approver` مستقل

تصمیم‌های قطعی مالک محصول که باید در هر پیاده‌سازی رعایت شوند:

1. گزارش تجمیعی شرکت برای مدیر شرکت و حسابداران منتخب با Permission مستقل `report.company_aggregate`.
2. دسترسی به گزارش تجمیعی به‌تنهایی مجوز مشاهده اسناد جزئی همه شعب نیست.
3. تأیید سند توسط نقش/مجوز مستقل `journal.approve` و ثبت‌کننده همان سند نمی‌تواند تأییدکننده آن باشد.
4. اصلاح فاکتور فروش به مجوز مستقل `invoice.sales.edit` نیاز دارد؛ عنوان فروشنده یا مدیر شعبه کافی نیست.
5. نقش سفارشی فقط از Permissionهای مجاز و با سقف اختیارات واگذارکننده ساخته می‌شود.
6. مدیر شعبه می‌تواند دعوت و لغو عضویت انجام دهد، اما حق انتساب نقش یا اعطای Permission ندارد. دعوت‌کردن به‌معنی اعطای نقش نیست.

### 4.1 سقف واگذاری نقش و Permission

برای ساخت یا انتساب نقش، فقط `role.manage` یا `role.assign` کافی نیست؛ باید ceiling نیز کنترل شود.

پیشنهاد کنترل سمت سرور:

- Permissionهای نقش جدید باید زیرمجموعه Permissionهای قابل واگذاری actor باشند.
- Permission باید `is_assignable=True` باشد.
- actor باید مجوز واگذاری در همان scope و target را داشته باشد.
- actor نمی‌تواند Permissionی را واگذار کند که خودش فقط از مسیر استثنایی/سیستمی دارد.
- نقش سفارشی نمی‌تواند `role.manage`، `role.assign`، `membership.revoke` یا مجوزهای غیرقابل‌واگذاری را به‌صورت خودکار دریافت کند.
- برای نقش‌های سیستمی، سیاست انتساب جدا و صریح تعریف شود؛ غیرقابل‌ویرایش بودن نقش به معنی غیرقابل‌انتساب بودن آن نیست.

مدیر شعبه مجوزهای `membership.invite` و `membership.revoke` را می‌تواند داشته باشد، اما `role.assign` و `role.manage` ندارد.

## 5. ActiveContext: شیء runtime، نه مدل دیتابیس

ActiveContext بهتر است dataclass immutable در لایه identity/access باشد؛ جدول مستقلی برای آن لازم نیست.

ساختار مفهومی:

```python
@dataclass(frozen=True)
class ActiveContext:
    user: User
    company: Company
    company_membership: CompanyMembership
    branch: Branch | None
    branch_membership: BranchMembership | None
    scope: Literal["branch", "company_aggregate"]
```

قواعد:

- session فقط شناسه شعبه انتخابی (و در صورت نیاز شناسه شرکت) را نگه می‌دارد؛ Roleها و Permissionها در session به‌عنوان حقیقت ذخیره نمی‌شوند.
- در هر درخواست، User فعال، CompanyMembership، BranchMembership، فعال‌بودن Company/Branch و انتساب نقش دوباره از DB بررسی می‌شوند.
- cache کوتاه‌مدت فقط با invalidation قطعی در تغییر membership/role قابل بررسی است؛ نسخه اول بهتر است بدون cache مجوز باشد.
- برای عملیات شعبه‌ای، scope=branch و branch/branch_membership الزامی است.
- برای گزارش تجمیعی، scope=company_aggregate فقط با Permission مستقل `report.company_aggregate` ساخته می‌شود؛ branch=None به‌تنهایی هرگز مجوز تجمیع نیست.
- endpoint انتخاب شعبه باید شناسه ارسالی را با عضویت فعال کاربر تطبیق دهد و سپس session را تغییر دهد.
- هیچ View یا Service نباید ActiveContext را از پارامترهای خام request بسازد؛ فقط factory مرکزی مجاز است.

API مفهومی:

```python
context = resolve_active_context(request)
require_permission(context, "invoice.sales.create")
documents = visible_documents(context)
```

خطاهای context باید صریح و fail-closed باشند: کاربر ناشناس، کاربر غیرفعال، عضویت نامعتبر، شعبه غیرفعال، عدم تطابق شرکت/شعبه یا scope نامجاز.

## 6. قواعد اعمال مجوز

### 6.1 محاسبه مجوز مؤثر

Permission مؤثر کاربر از اجتماع Permissionهای RoleAssignmentهای معتبر محاسبه می‌شود، با این شروط:

- User فعال است.
- CompanyMembership فعال است.
- برای مجوز شعبه‌ای، BranchMembership فعال است.
- Role فعال است.
- RoleAssignment لغو نشده است.
- Role و Permission از نظر scope سازگارند.
- Permission فعال است.

هیچ مجوزی از `is_staff`، `is_superuser`، عضویت صرف یا داده ارسالی Frontend مشتق نمی‌شود.

### 6.2 تفکیک گزارش شرکت از دسترسی به اسناد

`report.company_aggregate` فقط مسیر گزارش تجمیعی کنترل‌شده را باز می‌کند. این Permission نباید باعث شود `visible_documents` بدون محدودیت شعبه همه اسناد را برگرداند. دسترسی جزئی بین شعب، در صورت نیاز، Permission و مسیر مستقلی می‌خواهد که هنوز تصویب نشده است.

### 6.3 سازگاری با گردش سند

- ثبت‌کننده، تأییدکننده و قطعی‌کننده باید هویت‌های مستقل قابل audit داشته باشند.
- در Journal فیلدهای پیشنهادی `created_by`, `approved_by`, `finalized_by` است؛ زمان‌های فعلی حفظ می‌شوند.
- transition_journal باید actor واقعی و Permission متناسب با target را بررسی کند.
- برای تأیید، `created_by_id != approved_by_id` باید در Service و تست enforce شود.
- قطعی‌سازی `journal.finalize` از تأیید `journal.approve` مستقل است.
- وضعیت‌ها، مهلت اصلاح، دوره بسته و محدودیت تخصیص فعلی حفظ می‌شوند و RBAC جایگزین آن قواعد مالی نیست.

## 7. اتصال به Query و Serviceهای Accounting

### Query layer

توابع مرکزی پیشنهادی:

- `visible_branches(context)`
- `visible_journals(context)`
- `visible_documents(context)`
- `visible_attachments(context)`
- `visible_events(context)`

برای scope شعبه‌ای، QuerySet باید از ابتدا به branch معتبر محدود شود. برای detail/update/print/download نیز lookup باید از QuerySet محدودشده انجام شود، نه `Model.objects.get(pk=...)` عمومی.

برای Company aggregate فقط queryهای اختصاصی گزارش ساخته شوند؛ QuerySet عمومی اسناد تمام شرکت در اختیار View قرار نگیرد.

### Service layer

سرویس‌های حساس باید context را اجباری بگیرند و خودشان مجوز و scope را کنترل کنند؛ کنترل View مکمل است، نه جایگزین.

امضاهای مفهومی:

```python
register_operation(context=context, ...)
register_journal(context=context, ...)
transition_journal(context=context, journal_id=..., target=...)
allocate(context=context, payment_id=..., invoice_id=..., amount=...)
revise_operation(context=context, document_id=..., ...)
```

- branch از context استخراج می‌شود، نه از ورودی کاربر.
- همه resourceها با QuerySet مجاز خوانده می‌شوند.
- تراکنش DB، قفل‌گذاری و قواعد مالی فعلی حفظ می‌شوند.
- cross-branch allocation فعلی رد می‌شود تا تصمیم محصول درباره تسویه بین‌شعبه‌ای گرفته شود.
- actor_reference متنی برای عملیات جدید نباید شناسه دلخواه caller باشد؛ FK کاربر واقعی/actor استاندارد لازم است. مقادیر تاریخی حفظ می‌شوند.

## 8. چرخه عضویت و نشست

- غیرفعال‌شدن User، لغو CompanyMembership، لغو BranchMembership، غیرفعال‌شدن Branch و لغو RoleAssignment باید در درخواست بعدی دسترسی را بی‌اعتبار کند.
- انتخاب شعبه قبلی در session پس از لغو عضویت نباید قابل استفاده بماند.
- سیاست single-session یا multi-session تصمیم مستقلی است؛ در این سند فرض جدیدی درباره تعداد نشست‌ها تصویب نمی‌شود.
- revoke عضویت باید نشست‌های مرتبط را invalidate کند یا دست‌کم ActiveContext در هر درخواست را رد کند؛ کنترل DB در هر درخواست، مرجع نهایی امنیت است.
- ورود/خروج، تغییر رمز، بازیابی رمز، OTP/MFA و session lifecycle باید در طراحی endpointهای Identity جداگانه تعریف شوند؛ در مدل فعلی endpointهای identity قابل مشاهده نبودند.

## 9. Audit trail

برای تغییرات امنیتی یک مدل رویداد مستقل یا سازگار با AuditEvent لازم است. رویدادهای حداقل:

- دعوت، پذیرش، انقضا و لغو دعوت
- ایجاد/تعلیق/لغو/فعال‌سازی مجدد عضویت شرکت و شعبه
- ایجاد/ویرایش/غیرفعال‌سازی Role سفارشی
- افزودن/حذف Permission از Role
- واگذاری و لغو RoleAssignment
- تغییر شعبه فعال و رد context نامعتبر (در صورت نیاز عملیاتی)

هر رویداد باید actor واقعی، target، زمان، action، before/after حداقلی و correlation/request id داشته باشد. داده محرمانه، token خام، password و secret نباید در log ثبت شود. رویدادهای تاریخی `DocumentEvent` با actor_reference قدیمی نباید بازنویسی یا به هویت جعلی تبدیل شوند.

## 10. Permission catalog اولیه

این فهرست، دسته‌بندی پیشنهادی برای پیاده‌سازی است و به‌تنهایی تصویب grants نقش‌ها محسوب نمی‌شود:

- عمومی: `dashboard.view`
- فاکتور: `invoice.sales.view/create/edit/void`, `invoice.purchase.view/create/edit/void`
- Journal: `journal.view/create/edit/approve/finalize/void`
- عملیات مالی: `operation.view/create/edit/void`
- تسویه: `settlement.view/create`
- گزارش: `report.view/print/company_aggregate`
- پیوست: `attachment.view/upload`
- اطلاعات پایه: `master.view/create/edit/deactivate`
- دوره مالی: `fiscal_period.view/close/reopen`
- تنظیمات: `settings.view/manage`
- عضویت: `membership.invite/revoke`
- نقش: `role.view/create/edit/deactivate/assign`

مجوزهای مستقل حساس ممکن است لازم باشند؛ از جمله `role.assign.system`، مدیریت تنظیمات امنیتی و مشاهده جزئیات بین‌شعبه‌ای. هیچ‌کدام نباید ضمنی اعطا شوند.

## 11. Migration و ترتیب اجرایی پیشنهادی

هیچ Migration در این سند اجرا یا ساخته نشده است. ترتیب پیشنهادی برای PRهای اجرایی:

1. **Preflight:** بررسی Companyهای موجود، Branchهای یتیم/ناسازگار، Userهای فعال، شناسه‌های تکراری، و وضعیت واقعی migrationها؛ بدون نوشتن داده.
2. **Identity schema:** ایجاد CompanyMembership و BranchMembership و Invitation؛ بدون تغییر AUTH_USER_MODEL.
3. **RBAC catalog:** ایجاد Permission، Role، RolePermission و RoleAssignment؛ seed نسخه‌بندی‌شده Permissionها.
4. **Data backfill:** فقط پس از تعیین سیاست صریح برای کاربران/عضویت‌های موجود؛ هیچ کاربر یا نقش پیش‌فرضی بدون تصمیم مالک محصول ساخته نشود.
5. **Context resolver:** انتخاب شعبه امن و ActiveContext، همراه تست مستقل.
6. **Query scope:** انتقال مسیرهای list/detail/search/report/export/print/attachment/event به QuerySetهای محدودشده.
7. **Service enforcement:** اجباری‌کردن context و Permission در سرویس‌های مالی.
8. **HTTP enforcement:** ورود/خروج، middleware/decoratorهای مرکزی، پاسخ 401/403 و CSRF.
9. **Role grants:** seed نقش‌های پایه و grants فقط پس از تصویب ماتریس دقیق.
10. **Cutover:** تنها بعد از تست‌های امنیتی و مالی کامل؛ هیچ fallback عمومی یا حالت permissive باقی نماند.

در طول rollout نباید یک حالت موقت ایجاد شود که برای سازگاری با تست‌های قدیمی، endpointهای مالی بدون context/Permission باز بمانند. تست‌های ناشناس فعلی باید بازنویسی شوند.

## 12. تست‌های پذیرش لازم

### Identity و membership
- User بدون CompanyMembership فعال هیچ مسیر مالی ندارد.
- BranchMembership بدون CompanyMembership فعال مؤثر نیست.
- عضویت شعبه‌ای به Branch شرکت دیگر متصل نمی‌شود.
- Branch غیرفعال context ایجاد نمی‌کند.
- دعوت منقضی، لغوشده، دست‌کاری‌شده یا قبلاً مصرف‌شده پذیرفته نمی‌شود.
- دعوت شعبه‌ای هیچ Role یا Permission اعطا نمی‌کند.
- revoke/suspend عضویت در درخواست بعدی فوراً مؤثر است.

### RBAC
- User بدون RoleAssignment هیچ Permission کسب‌وکاری ندارد.
- Role غیرفعال و Assignment لغوشده مجوز نمی‌دهند.
- Role branch-scope در شعبه دیگر معتبر نیست.
- نقش سفارشی نمی‌تواند Permission غیرقابل‌واگذاری بگیرد.
- واگذارکننده نمی‌تواند بیش از ceiling خود Permission واگذار کند.
- BranchManager نمی‌تواند Role بسازد، ویرایش کند یا انتساب دهد.
- is_staff/is_superuser به‌تنهایی مجوز Accounting ایجاد نمی‌کند.

### ActiveContext و IDOR
- branch id دست‌کاری‌شده رد می‌شود.
- کاربر شعبه A با PK سند، Journal، پیوست یا رویداد شعبه B دسترسی نمی‌گیرد.
- session دارای branch قدیمی پس از revoke معتبر نیست.
- scope=company_aggregate بدون Permission مستقل رد می‌شود.
- Permission گزارش تجمیعی، دسترسی جزئی به سند شعب دیگر ایجاد نمی‌کند.

### تفکیک وظایف و حسابداری
- ثبت‌کننده نمی‌تواند همان Journal را تأیید کند.
- approver بدون Permission ثبت/اصلاح/ابطال انجام نمی‌دهد.
- finalize بدون Permission مستقل رد می‌شود.
- اصلاح فاکتور فروش بدون `invoice.sales.edit` رد می‌شود.
- قواعد دوره بسته، مهلت اصلاح، تراز، تخصیص و cross-branch settlement همچنان برقرارند.
- تمام تست‌های مالی موجود پس از تغییرات بدون regression موفق می‌شوند.

## 13. موارد باز که باید پیش از کدنویسی نهایی شوند

این سند تصمیم‌های مصوب را تغییر نمی‌دهد. موارد زیر همچنان بازند:

1. grants دقیق هر نقش پایه و فهرست Permissionهای غیرقابل‌واگذاری.
2. چه کسی مجاز است `company_admin` و `approver` را انتساب دهد و فرایند اولیه bootstrap مدیر شرکت چیست.
3. مرجع انتخاب حسابداران مجاز به گزارش تجمیعی و فرایند اعطای/لغو آن.
4. سیاست دعوت شرکت در برابر دعوت شعبه و اینکه مدیر شرکت چه اطلاعاتی برای دعوت لازم دارد.
5. سیاست یکتایی و تأیید email؛ موبایل فعلی unique است اما verified flag در مدل User دیده نشد.
6. جزئیات enforce کردن singleton Company در schema و رفتار امن در صورت صفر/چند Company.
7. سیاست نشست هم‌زمان، MFA/OTP و بازیابی حساب.
8. آیا دسترسی جزئی cross-branch برای نقش مدیر شرکت لازم است یا فقط گزارش تجمیعی؛ تا تصویب، دسترسی جزئی پیش‌فرض ممنوع می‌ماند.

## 14. محدوده این سند و وضعیت اجرا

- این سند فقط طراحی معماری است.
- هیچ مدل، Migration، View، Service، URL یا تستی تغییر نکرده است.
- هیچ تستی اجرا نشده است.
- هیچ دیتابیس، VPS یا محیط Production خوانده یا تغییر داده نشده است.
- هیچ Migration، seed، backfill یا deployment اجرا نشده است.
- این سند مجوز تغییر دیتابیس یا اعطای دسترسی عملیاتی نیست.
