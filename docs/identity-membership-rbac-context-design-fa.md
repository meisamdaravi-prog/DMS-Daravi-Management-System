# طراحی هویت، عضویت، نقش و Active Context در DMS Phase 1

وضعیت: **تصویب معماری ماتریس نقش‌های پایه و Bootstrap مدیر شرکت در محدوده تصمیم‌های ثبت‌شده مالک محصول؛ مبنای PR اجرایی مستقل. این سند به‌تنهایی مجوز Merge، استقرار یا Migration روی Production نیست.**

مبنای بررسی: شاخه `main` در commit `1e6344dcb9980a23e1b76eb8f0a2e99cdca2fc4ee0940643a4229365b6c2af0e` و تصمیم‌های مصوب مالک محصول تا 2026-12-31.

## 1. هدف و اصول غیرقابل‌نقض

این طراحی لایه هویت و دسترسی سامانه تک‌شرکتی/چندشعبه‌ای را آماده می‌کند، بدون آنکه مدل کاربر فعلی یا هسته حسابداری بی‌دلیل بازنویسی شود.

1. هویت شخصی، عضویت شرکت، عضویت شعبه، نقش و مجوز مفاهیم جدا هستند؛ «مدیر ارشد سامانه» اختیار سراسری Platform دارد و با `company_admin` یکسان نیست.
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
- اختیار مدیر ارشد سامانه باید با انتساب صریح Platform مدل شود؛ `is_superuser` جایگزین آن نیست.
- تغییر AUTH_USER_MODEL یا جایگزینی User پیشنهاد نمی‌شود.
- email فعلی unique/verified نیست؛ mobile یکتایی مشروط دارد. دعوت نباید صرفاً بر اساس ایمیل تأییدنشده حسابی را تصاحب کند.

### 2.2 Company موجود، همان سازمان حقوقی است

در `accounting/models.py` مدل `Company` و `Branch.company` از قبل وجود دارند. تصمیم محصول یک شرکت و چند شعبه است.

بنابراین پیشنهاد نمی‌شود مدل موازی `Organization` ایجاد کنیم. نام مدل عضویت در کد `CompanyMembership` خواهد بود؛ از نظر مفهومی همان عضویت سازمانی است، اما مستقیماً به Company فعلی متصل می‌شود. این کار از دو منبع حقیقت برای شرکت جلوگیری می‌کند.

قید تک‌شرکتی باید در schema و سرویس ایجاد/مدیریت شرکت enforce شود؛ اتکا به اینکه «فعلاً فقط یک رکورد داریم» کافی نیست. پیش از Migration باید تعداد Companyهای موجود بررسی شود. طراحی جزئی قید singleton و backfill در طرح Migration جداگانه تثبیت می‌شود.

### 2.3 داده‌های پایه مشترک می‌مانند

Account، Detail، Party، Unit و Item به CompanyMembership یا BranchMembership متصل نمی‌شوند. آن‌ها کاتالوگ مشترک همان شرکت‌اند. این طراحی فیلد company_id یا branch_id تکراری به این مدل‌ها اضافه نمی‌کند.

## 3. مدل‌های پیشنهادی

### 3.1 اختیار سراسری مدیر ارشد سامانه (Platform Senior Admin)

مدیر ارشد سامانه در لایه Platform و بالاتر از Company قرار دارد؛ این اختیار با `company_admin` یک شرکت تفاوت دارد و از عضویت شرکت/شعبه حاصل نمی‌شود.

- کاتالوگ مستقل Platform شامل `platform.permission.delegate`، `platform.company_admin.bootstrap`، `platform.company_admin.manage`، `platform.aggregate_report.grant`، `platform.security_policy.manage`، `platform.mfa.account.manage` و `platform.account_recovery.manage` است. هرکدام مجوز مستقل، قابل لغو و ممیزی‌شده‌اند؛ `platform.account_recovery.delegate` فقط اجازه تفویض مجوزهای بازیابی را می‌دهد و به‌تنهایی عملیات بازیابی حساب نیست.
- انتساب این اختیارات باید صریح، قابل لغو و ممیزی‌شده باشد. `is_staff` و `is_superuser` جایگزین آن نیستند.
- مدیر ارشد می‌تواند نخستین `company_admin` را تعریف کند؛ هیچ شخص از پیش‌تعیین‌شده یا الزام محصولی برای هویت ثابت مدیر شرکت وجود ندارد.
- مدیر ارشد می‌تواند اختیارهای محدود مدیریت سیاست امنیتی و بازیابی حساب را به کاربران منتخب تفویض کند.
- اختیار Platform به‌خودی‌خود دسترسی به اسناد Accounting شرکت‌ها نمی‌دهد.

### 3.2 CompanyMembership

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

### 3.3 BranchMembership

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

### 3.4 MembershipInvitation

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

### 3.5 Permission

کاتالوگ مرکزی و کنترل‌شده مجوزهای سامانه.

فیلدهای پیشنهادی:

| فیلد | توضیح |
|---|---|
| code | شناسه یکتا مانند `invoice.sales.create` |
| name | عنوان نمایشی |
| scope | platform / company / branch / personal |
| description | توضیح دقیق اثر مجوز |
| is_assignable | آیا در نقش سفارشی قابل انتخاب است؟ |
| direct_grant_allowed | آیا فقط از مسیر CompanyPermissionGrant قابل اعطا است؟ |
| is_delegable | آیا دارنده مجوز Platform می‌تواند آن را تفویض کند؟ |
| is_active | فعال بودن در نسخه جاری کاتالوگ |

قواعد:

- Permissionها از طریق migration/کد نسخه‌بندی‌شده seed می‌شوند، نه اینکه مدیر عادی بتواند مجوز جدید بسازد.
- حذف فیزیکی Permission استفاده‌شده ممنوع؛ deprecate/inactive شود.
- مجوزهای حساس مانند واگذاری نقش، مدیریت نقش، دسترسی تجمیعی، تنظیمات امنیتی و عملیات سیستمی می‌توانند `is_assignable=False` داشته باشند.
- Scope هر Permission ثابت و سمت سرور تعیین می‌شود؛ client نمی‌تواند scope را انتخاب کند.

### 3.6 Role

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


### 3.8 مجوزهای مستقیم Platform و Company

مجوزهای Platform از Roleهای شرکت/شعبه مستقل‌اند و فقط از طریق انتساب صریح Platform معتبر می‌شوند:

- `PlatformPermissionGrant`: شامل User، Permission با scope=platform، صادرکننده، زمان صدور، لغوکننده و زمان لغو. یکتایی انتساب فعال برای هر (user, permission) در دیتابیس enforce می‌شود.
- `PlatformDelegation`: شامل delegator، delegate، Permission مشخص، زمان صدور/انقضا، لغوکننده و زمان لغو است. فقط دارنده `platform.permission.delegate` می‌تواند مجوزهای Platform علامت‌خورده به‌عنوان delegable را تفویض کند؛ self-grant و تفویض زنجیره‌ای ممنوع است. هر Delegation باید به یک PlatformPermissionGrant فعال و قابل ردیابی منتهی شود.
- مجوزهای امنیتی قابل تفویض فقط همان کدهای صریحی هستند که در کاتالوگ به‌عنوان delegable علامت‌گذاری شده‌اند؛ مدیر شرکت و مدیر شعبه هیچ اختیار Platform ضمنی ندارند.

مجوز مستقیم گزارش تجمیعی حسابداران نیز از Role مستقل است:

- `CompanyPermissionGrant`: شامل CompanyMembership، Permission با scope=company و direct_grant_allowed، صادرکننده Platform مجاز، زمان صدور و اطلاعات لغو. در نسخه اول فقط `report.company_aggregate` از این مسیر grant مستقیم می‌گیرد.
- `BranchPermissionGrant`: شامل BranchMembership، Permission با scope=branch و direct_grant_allowed، صادرکننده مجاز company_admin، زمان صدور و اطلاعات لغو. در نسخه اول فقط `invoice.sales.edit` از این مسیر grant مستقیم می‌گیرد؛ BranchMembership و CompanyMembership هر دو باید فعال باشند.
- در نسخه اول فقط `report.company_aggregate` از این مسیر grant مستقیم می‌گیرد؛ گیرنده باید CompanyMembership فعال داشته باشد.
- grant به یک شرکت محدود است، قابل لغو و AuditEvent آن شامل actor، target، scope، before/after و correlation id است.
- این grant فقط سرویس گزارش تجمیعی را مجاز می‌کند و هرگز وارد QuerySet عمومی اسناد یا ActiveContext شعبه‌ای نمی‌شود.
- BranchPermissionGrant فقط در BranchMembership متناظر معتبر است؛ اعطای آن به یک شعبه هیچ اثری بر شعبه دیگر ندارد و با لغو عضویت شعبه‌ای فوراً بی‌اثر می‌شود.

### 3.9 ریشه اعتماد Platform

اولین مدیر ارشد سامانه با یک فرایند جدا از Bootstrap مدیر شرکت ایجاد می‌شود: اپراتور مورد اعتماد استقرار، از shell/محیط مدیریتی غیرعمومی، یک User موجود و هویت تأییدشده را صریحاً انتخاب می‌کند و فرمان اختصاصی Platform را با تأیید تعاملی اجرا می‌کند. فرمان نخستین مدیر ارشد را با کاتالوگ کامل مجوزهای Platform و PlatformPermissionGrantهای صریح ایجاد و AuditEvent با actor_type=deployment_operator و شناسه اپراتور تأییدشده ثبت می‌کند؛ هیچ endpoint عمومی، seed ثابت، رمز پیش‌فرض یا اتکا به `is_staff`/`is_superuser` وجود ندارد. این عملیات فقط یک‌بار و fail-closed است و جایگزینی/افزودن مدیر ارشد بعدی نیازمند مجوز Platform و audit مستقل خواهد بود.

## 4. نقش‌های پایه و تصمیم‌های مصوب

نام‌های زیر و grants دقیق مندرج در بخش 17، ماتریس مصوب فاز اول هستند؛ تغییر آن‌ها فقط با تصمیم مالک محصول و تغییر نسخه‌بندی‌شده انجام می‌شود:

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

این فهرست کاتالوگ canonical فاز اول است؛ grants نقش‌ها مطابق ماتریس مصوب بخش 17 و مجوزهای Platform مطابق بخش 3.1 هستند:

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
- عضویت: `membership.view/invite/revoke`
- نقش: `role.view/create/edit/deactivate/assign`
- Platform: `platform.company_admin.bootstrap/manage`, `platform.aggregate_report.grant`, `platform.security_policy.manage`, `platform.mfa.account.manage`, `platform.account_recovery.manage/delegate`

مجوزهای مستقل حساس ممکن است لازم باشند؛ از جمله `role.assign.system`، مدیریت تنظیمات امنیتی و مشاهده جزئیات بین‌شعبه‌ای. هیچ‌کدام نباید ضمنی اعطا شوند.

## 11. Migration و ترتیب اجرایی پیشنهادی

هیچ Migration در این سند اجرا یا ساخته نشده است. ترتیب پیشنهادی برای PRهای اجرایی:

1. **Preflight:** بررسی Companyهای موجود، Branchهای یتیم/ناسازگار، Userهای فعال، شناسه‌های تکراری، و وضعیت واقعی migrationها؛ بدون نوشتن داده.
2. **Platform root of trust:** ایجاد مدل‌های PlatformPermissionGrant و PlatformDelegation و فرمان bootstrap اولیه مدیر ارشد؛ اجرای آن فقط توسط اپراتور مورد اعتماد استقرار، از محیط مدیریتی غیرعمومی و با انتخاب صریح User موجود، تأیید تعاملی و AuditEvent ممکن است. هیچ مدیر ارشد پیش‌فرض یا هویت ثابت seed نمی‌شود.
3. **Identity schema:** ایجاد CompanySingleton، BootstrapRecord، CompanyMembership و BranchMembership و Invitation؛ بدون تغییر AUTH_USER_MODEL.
4. **RBAC catalog:** ایجاد Permission، Role، RolePermission، RoleAssignment، PlatformPermissionGrant، PlatformDelegation و CompanyPermissionGrant؛ seed نسخه‌بندی‌شده و idempotent کاتالوگ مجوزها.
5. **Data backfill:** فقط پس از تعیین سیاست صریح برای کاربران/عضویت‌های موجود؛ هیچ کاربر یا نقش پیش‌فرضی بدون تصمیم مالک محصول ساخته نشود.
6. **Context resolver:** انتخاب شعبه امن و ActiveContext، همراه تست مستقل.
7. **Query scope:** انتقال مسیرهای list/detail/search/report/export/print/attachment/event به QuerySetهای محدودشده.
8. **Service enforcement:** اجباری‌کردن context و Permission در سرویس‌های مالی.
9. **HTTP enforcement:** ورود/خروج، middleware/decoratorهای مرکزی، پاسخ 401/403 و CSRF.
10. **Role grants:** seed نقش‌های پایه و grants مصوب بخش 17؛ `report.company_aggregate` برای حسابداران فقط با CompanyPermissionGrant مستقل.
11. **Cutover:** تنها بعد از تست‌های امنیتی و مالی کامل؛ هیچ fallback عمومی یا حالت permissive باقی نماند.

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

## 13. تصمیم‌های تکمیلی پیشنهادی

بخش‌های 15 تا 17 این سند، دو موضوع قبلاً باز یعنی Bootstrap نخستین مدیر شرکت و grants دقیق نقش‌های پایه را به یک طراحی منسجم تبدیل می‌کنند. این‌ها پیشنهادهای معماری آماده تصویب‌اند؛ تا زمان تصویب مالک محصول، نباید به‌عنوان مجوز پیاده‌سازی Production یا اعطای دسترسی تلقی شوند.

مواردی که همچنان نیازمند تصمیم مستقل مالک محصول‌اند:

1. هویت شخص نخستین مدیر شرکت و روش تحویل امن اطلاعات ورود را مدیر ارشد سامانه تعیین می‌کند؛ هیچ هویت یا کانال ثابتی از طرف محصول تحمیل نمی‌شود. این تصمیم قطعی است.
2. مدیر ارشد سامانه حسابداران منتخب مجاز به `report.company_aggregate` را تعیین و grant مستقیم و ممیزی‌شده را صادر/لغو می‌کند. این تصمیم قطعی است.
3. سیاست MFA/OTP و بازیابی حساب در اختیار مدیر ارشد سامانه است؛ او می‌تواند مجوزهای مشخص و محدود را به کاربران منتخب تفویض کند. این تصمیم قطعی است.
4. دسترسی جزئی cross-branch برای مدیر شرکت یا حسابدار منتخب تصویب نشده و ممنوع می‌ماند؛ `report.company_aggregate` فقط خروجی تجمیعی کنترل‌شده را مجاز می‌کند.
5. سیاست شماره‌گذاری اسناد و تسویه بین‌شعبه‌ای طبق موارد باز محصول باقی می‌ماند؛ ماتریس Identity/RBAC آن‌ها را تغییر نمی‌دهد.
6. فرایند ایجاد Company از Bootstrap مدیر شرکت جداست. Bootstrap مدیر شرکت دقیقاً یک رکورد Company موجود را پیش‌شرط می‌گیرد و Company یا Branch ایجاد/ادغام/حذف نمی‌کند.

## 14. محدوده این سند و وضعیت اجرا

- این سند فقط طراحی معماری است.
- هیچ مدل، Migration، View، Service، URL یا تستی تغییر نکرده است.
- هیچ تستی اجرا نشده است.
- هیچ دیتابیس، VPS یا محیط Production خوانده یا تغییر داده نشده است.
- هیچ Migration، seed، backfill یا deployment اجرا نشده است.
- این سند مجوز تغییر دیتابیس یا اعطای دسترسی عملیاتی نیست.


## 15. فرایند امن ایجاد نخستین مدیر شرکت (Bootstrap Company Admin)

### 15.1 اصل امنیتی و مرز اختیار

Bootstrap فرایند کنترل‌شده Platform است، نه ثبت‌نام عمومی. طبق تصمیم مالک محصول، انتخاب هویت نخستین مدیر شرکت در اختیار مدیر ارشد سامانه است و هیچ هویت ثابت یا الزام محصولی برای شخص/سمت مشخص مدیر شرکت وجود ندارد. هدف فقط ایجاد نخستین هویت مدیریتی کسب‌وکاری برای Company موجود است.

- مدیر ارشد سامانه از مسیر مدیریتی مورد اعتماد و با `platform.company_admin.bootstrap` مدیر شرکت را تعریف/ایجاد می‌کند؛ مسیر می‌تواند command یا پنل Platform باشد، اما endpoint عمومی نیست.
- شخص انتخاب‌شده و روش تحویل امن اطلاعات ورود را مدیر ارشد تعیین می‌کند؛ سامانه هویت ثابت یا روش واحدی را تحمیل نمی‌کند. رمز خام نباید log یا در آرگومان CLI ذخیره شود و فقط hash رمز نگهداری می‌شود.
- هیچ URL عمومی، فرم ثبت‌نام، API مخفی، query parameter، fixture عمومی یا seed خودکار نباید بتواند نخستین مدیر را ایجاد کند.
- فرمان نباید از `createsuperuser` یا `is_superuser` برای اعطای دسترسی کسب‌وکاری استفاده کند.
- حساب ایجادشده `is_staff=False` و `is_superuser=False` می‌ماند؛ دسترسی فقط از CompanyMembership و RoleAssignment با نقش `company_admin` حاصل می‌شود.
- رمز عبور در آرگومان خط فرمان، فایل، log، shell history یا متغیر محیطی قرار نمی‌گیرد؛ دریافت امن تعاملی و اعتبارسنجی با password validators الزامی است.
- هیچ مقدار پیش‌فرض یا رمز ثابت، کاربر demo، کاربر ناشناس یا مدیر اضطراری دائمی ساخته نمی‌شود.

### 15.2 پیش‌شرط‌های اجباری (fail-closed)

فرمان پیشنهادی: `python manage.py bootstrap_company_admin`

پیش از هر نوشتن داده، همه شروط زیر بررسی می‌شوند؛ نقض هر شرط باید فرمان را بدون تغییر DB متوقف کند:

1. محیط اجرایی صریحاً مشخص و قابل تشخیص باشد؛ اجرای ناخواسته در محیط اشتباه ممنوع. در Production، اجرای فرمان باید با تأیید تعاملی نام محیط/DB و `--confirm` صریح انجام شود؛ مقدار secret یا password در آرگومان نباشد.
2. migrationهای لازم برای CompanyMembership، Role، Permission، RoleAssignment و BootstrapRecord اعمال شده باشند؛ فرمان خودش migration اجرا نمی‌کند.
3. دقیقاً یک رکورد Company موجود باشد. مدل فعلی `Company` فیلد `is_active` ندارد؛ بنابراین فرمان نباید وضعیت فعال فرضی را بررسی کند. صفر یا بیش از یک رکورد Company باعث توقف می‌شود؛ فرمان Company نمی‌سازد و Companyها را ادغام/حذف نمی‌کند. یکتایی تک‌شرکتی با مدل singleton و قید دیتابیس در Migration اجرایی enforce می‌شود.
4. کاتالوگ Permission و نقش سیستمی `company_admin` با نسخه مورد انتظار seed شده باشند و نقش قابل‌تغییر توسط فرمان نباشد.
5. هیچ BootstrapRecord تکمیل‌شده و هیچ CompanyMembership/RoleAssignment فعال با نقش `company_admin` برای آن Company وجود نداشته باشد. وجود مورد مبهم/نیمه‌کاره نیز توقف و بررسی دستی می‌خواهد؛ فرمان رکوردهای قبلی را تصاحب یا پاک‌سازی نمی‌کند.
6. کاربر هدف با username نرمال‌شده مشخص شود. اگر User از قبل وجود دارد، فرمان به‌صورت پیش‌فرض متوقف می‌شود؛ اتصال حساب موجود فقط با مسیر جداگانه و تأیید مالکیت هویت مجاز است و در Bootstrap خودکار انجام نمی‌شود.
7. username معتبر، یکتا و غیرقابل‌ابهام باشد؛ داده تماس تأییدنشده به‌عنوان اثبات مالکیت پذیرفته نمی‌شود.

### 15.2.1 قرارداد دیتابیس Singleton و BootstrapRecord

- مدل `accounting.Company` دارای `singleton_key=1` با قید UNIQUE است؛ بنابراین ساخت دومین Company در خود دیتابیس ناممکن است و اگر داده موجود بیش از یک Company داشته باشد، Migration باید fail شود.
- `CompanySingleton` یک جدول تک‌ردیفی با کلید ثابت `id=1` و فیلد OneToOne به Company است. ساخت ردیف دوم در خود دیتابیس ناممکن است.
- پیش از ایجاد این رابطه، migration اجرایی تعداد Companyهای موجود را بررسی می‌کند؛ اگر تعداد دقیقاً یک نیست، migration باید fail و داده‌ها را دست‌نخورده باقی بگذارد.
- `BootstrapRecord.company` رابطه OneToOne به Company است؛ `user` نیز OneToOne به User است تا یک کاربر/شرکت دو بار bootstrap نشود.
- فیلدهای حداقلی BootstrapRecord: company، user، initiated_by (مدیر ارشد)، created_at، catalog_version و execution_id یکتا. هیچ رمز، token یا secret ذخیره نمی‌شود.
- رکورد Bootstrap فقط در همان تراکنش موفق ایجاد می‌شود؛ وضعیت نیمه‌کاره با transaction rollback ممکن نیست. وجود داده قدیمی ناسازگار، به‌جای repair خودکار، موجب توقف fail-closed می‌شود.

### 15.3 توالی تراکنشی

تمام تغییرات داده‌ای در یک تراکنش اتمیک انجام می‌شوند:

1. قفل‌گذاری روی رکورد ثابت `CompanySingleton` با کلید ثابت 1 و سپس قفل رکورد Company متصل به آن؛ قید CHECK روی کلید ثابت و OneToOne به Company مانع ساخت singleton دوم می‌شود. قفل باید مانع دو اجرای هم‌زمان باشد.
2. `BootstrapRecord.company` باید OneToOne باشد و رکورد Bootstrap، عضویت و انتساب نقش فقط در همان تراکنش ایجاد شوند؛ قید یکتای دیتابیس آخرین سد اجرای هم‌زمان/تکراری است.
3. بازبینی مجدد همه پیش‌شرط‌ها درون همان تراکنش.
4. دریافت و اعتبارسنجی رمز اولیه به‌صورت تعاملی و امن؛ ذخیره فقط hash استاندارد Django.
5. ایجاد User فعال با `force_password_change=True`، بدون staff/superuser.
6. ایجاد CompanyMembership فعال.
7. ایجاد RoleAssignment واحد به نقش سیستمی `company_admin` در scope شرکت؛ هیچ BranchMembership یا نقش شعبه‌ای خودکار ساخته نمی‌شود.
8. ثبت BootstrapRecord شامل Company، User، مدیر ارشد actor، زمان، نسخه کاتالوگ مجوز و شناسه اجرای یکتا؛ secret/password/token در آن ثبت نمی‌شود.
9. ثبت AuditEvent متناظر برای bootstrap و انتساب نقش.
10. commit فقط در صورت موفقیت تمام مراحل؛ هر خطا rollback کامل.

اگر موتور DB قفل‌گذاری مناسب را پشتیبانی نکند، استفاده از قید یکتای DB برای singleton و مدیریت IntegrityError الزامی است؛ صرفاً چک application-level کافی نیست.

### 15.4 وضعیت پس از Bootstrap

- اولین ورود فقط با نام کاربری و رمز اولیه انجام می‌شود؛ کاربر به مسیر تغییر رمز اجباری هدایت می‌شود.
- تا زمانی که رمز تغییر نکرده، دسترسی به عملیات عادی Accounting، گزارش‌ها و مدیریت اعضا مسدود است.
- پس از تغییر رمز، ActiveContext شرکت resolve می‌شود؛ مدیر شرکت برای عملیات شعبه‌ای باید عضویت/نقش شعبه‌ای معتبر داشته باشد. نقش company_admin به‌تنهایی دسترسی به جزئیات اسناد همه شعب ایجاد نمی‌کند.
- گزارش تجمیعی فقط از مسیر گزارش اختصاصی و با `report.company_aggregate` مجاز است؛ مدیر ارشد کاربران مجاز را تعیین می‌کند.
- سیاست MFA/OTP، سطح اجبار و قواعد بازیابی حساب را مدیر ارشد تعیین می‌کند و می‌تواند این اختیار را با مجوز صریح Platform به کاربران منتخب تفویض کند. هر تغییر سیاست یا اقدام بازیابی باید ممیزی شود.
- ایجاد مدیر دوم، جایگزینی مدیر، بازیابی دسترسی و انتقال مالکیت، فرایندهای جداگانه با احراز هویت قوی، تأیید دو مرحله‌ای و AuditEvent هستند؛ اجرای دوباره Bootstrap راه جایگزین نیست.

### 15.5 رفتارهای ممنوع و تست‌های Bootstrap

فرمان هرگز نباید:
- Company، Branch یا داده‌های حسابداری را خودکار ایجاد/تغییر دهد.
- User موجود را بدون اثبات مالکیت به مدیر تبدیل کند.
- بیش از یک مدیر اولیه بسازد یا در اجرای مجدد نقش اضافه کند.
- در صورت نیمه‌کاره بودن داده‌ها، به‌صورت حدسی repair یا cleanup کند.
- Permissionهای جدید یا نقش سیستمی را هنگام اجرا از ورودی کاربر بپذیرد.
- رمز، token، اطلاعات احراز هویت یا داده حساس را log کند.

تست‌های لازم:
- صفر Company، دو Company، Company نامعتبر یا وجود بیش از یک رکورد Company: توقف بدون نوشتن؛ مدل فعلی Company فیلد active ندارد.
- اجرای دوم و اجرای هم‌زمان: دقیقاً یک Bootstrap موفق.
- وجود User با username هدف، مدیر قبلی یا BootstrapRecord نیمه‌کاره: توقف امن.
- شکست در هر مرحله میانی: rollback کامل User، Membership، Assignment و Audit.
- رمز ضعیف/تأییدنشده: عدم ایجاد داده.
- User خروجی staff/superuser نیست و `force_password_change=True` دارد.
- کاربر بدون تغییر رمز نمی‌تواند endpoint مالی یا مدیریتی را فراخوانی کند.
- اجرای فرمان در محیط اشتباه یا بدون `--confirm` تولیدی: رد.
- هیچ endpoint عمومی برای Bootstrap وجود ندارد.


## 16. کاتالوگ دقیق Permissionهای فاز اول

Permissionها granular، ثابت و seedشده از کد هستند. هر Permission دقیقاً یک scope دارد؛ نقش شعبه‌ای فقط Permissionهای branch-scope و نقش شرکتی فقط Permissionهای company-scope می‌گیرد. Permissionهای Platform نیز فقط از مسیر PlatformPermissionGrant معتبرند.

| حوزه | Permission | Scope | اثر مجاز |
|---|---|---|---|
| داشبورد | `dashboard.view` | branch | مشاهده داشبورد شعبه فعال |
| اسناد | `journal.view` | branch | مشاهده Journalهای شعبه |
| اسناد | `journal.create` | branch | ثبت Journal جدید |
| اسناد | `journal.edit` | branch | ویرایش Journal غیرقطعی در حدود قواعد مالی |
| اسناد | `journal.approve` | branch | تأیید Journal توسط approver مستقل |
| اسناد | `journal.finalize` | branch | قطعی‌سازی Journal تأییدشده |
| اسناد | `journal.void` | branch | ابطال Journal در حدود قواعد مالی |
| فاکتور فروش | `invoice.sales.view` | branch | مشاهده فاکتورهای فروش شعبه |
| فاکتور فروش | `invoice.sales.create` | branch | ایجاد فاکتور فروش ریالی |
| فاکتور فروش | `invoice.sales.edit` | branch | اصلاح فاکتور فروش فقط با BranchPermissionGrant مستقیم و مستقل |
| فاکتور فروش | `invoice.sales.edit.grant` | company | صدور/لغو مجوز مستقل اصلاح فاکتور فروش برای کاربر شعبه؛ فقط company_admin |
| فاکتور فروش | `invoice.sales.void` | branch | ابطال فاکتور فروش در حدود قواعد مالی |
| فاکتور خرید | `invoice.purchase.view` | branch | مشاهده فاکتورهای خرید شعبه |
| فاکتور خرید | `invoice.purchase.create` | branch | ایجاد فاکتور خرید ریالی |
| فاکتور خرید | `invoice.purchase.edit` | branch | اصلاح فاکتور خرید در حدود قواعد مالی |
| فاکتور خرید | `invoice.purchase.void` | branch | ابطال فاکتور خرید در حدود قواعد مالی |
| عملیات مالی | `operation.view` | branch | مشاهده دریافت/پرداخت/عملیات مالی شعبه |
| عملیات مالی | `operation.create` | branch | ثبت عملیات مالی شعبه |
| عملیات مالی | `operation.edit` | branch | اصلاح عملیات غیرقطعی در حدود قواعد مالی |
| عملیات مالی | `operation.void` | branch | ابطال عملیات مالی در حدود قواعد مالی |
| تسویه | `settlement.view` | branch | مشاهده تخصیص‌ها و تسویه‌های همان شعبه |
| تسویه | `settlement.create` | branch | ایجاد تخصیص/تسویه همان شعبه؛ cross-branch ممنوع |
| گزارش | `report.view` | branch | مشاهده گزارش شعبه فعال |
| گزارش | `report.print` | branch | چاپ گزارش همان شعبه |
| گزارش | `report.company_aggregate` | company | فقط گزارش تجمیعی؛ direct_grant_allowed=true و is_assignable=false |
| پیوست | `attachment.view` | branch | مشاهده/دانلود پیوست سند مجاز همان شعبه |
| پیوست | `attachment.upload` | branch | بارگذاری پیوست برای سند مجاز همان شعبه |
| شعبه | `branch.manage` | company | ایجاد/ویرایش/غیرفعال‌سازی شعبه‌های شرکت |
| اطلاعات پایه | `master.view` | company | مشاهده کاتالوگ مشترک در سطح شرکت |
| اطلاعات پایه | `master.branch.view` | branch | مشاهده کاتالوگ مشترک از context شعبه |
| اطلاعات پایه | `master.branch.create` | branch | ایجاد داده پایه مشترک از context شعبه؛ اثر در کل شرکت |
| اطلاعات پایه | `master.branch.edit` | branch | ویرایش داده پایه مشترک از context شعبه؛ اثر در کل شرکت |
| اطلاعات پایه | `master.deactivate` | company | غیرفعال‌سازی داده پایه؛ حذف فیزیکی داده استفاده‌شده ممنوع |
| دوره مالی | `fiscal_period.view` | company | مشاهده وضعیت دوره‌ها در سطح شرکت |
| دوره مالی | `fiscal_period.branch.view` | branch | مشاهده دوره‌های لازم برای عملیات شعبه فعال |
| دوره مالی | `fiscal_period.close` | company | بستن دوره با قواعد قطعی حسابداری |
| دوره مالی | `fiscal_period.reopen` | company | بازگشایی دوره با مجوز حساس مستقل |
| عضویت شرکت | `membership.company.view` | company | مشاهده عضویت‌های شرکت |
| عضویت شرکت | `membership.company.invite` | company | دعوت به عضویت شرکت یا شعبه، بدون اعطای نقش |
| عضویت شرکت | `membership.company.revoke` | company | لغو عضویت شرکت یا شعبه در scope مجاز |
| عضویت شعبه | `membership.branch.view` | branch | مشاهده عضویت‌های همان شعبه |
| عضویت شعبه | `membership.branch.invite` | branch | دعوت به همان شعبه، بدون اعطای نقش |
| عضویت شعبه | `membership.branch.revoke` | branch | لغو عضویت همان شعبه؛ بدون لغو CompanyMembership |
| نقش | `role.view` | company | مشاهده نقش‌ها و grants شرکت |
| نقش | `role.create` | company | ساخت نقش سفارشی محدود به ceiling |
| نقش | `role.edit` | company | تغییر نقش سفارشی محدود به ceiling |
| نقش | `role.deactivate` | company | غیرفعال‌سازی نقش سفارشی |
| نقش | `role.assign` | company | انتساب نقش پایه/سفارشی در scope مجاز |
| تنظیمات | `settings.view` | company | مشاهده تنظیمات کسب‌وکاری |
| تنظیمات | `settings.manage` | company | مدیریت تنظیمات مجاز شرکت |
| حساب کاربری | `user.manage` | company | مدیریت وضعیت حساب در حدود سیاست؛ بدون مشاهده/تغییر رمز |
| Platform | `platform.permission.delegate` | platform | تفویض مجوزهای Platform مشخص؛ بدون تفویض زنجیره‌ای |
| Platform | `platform.company_admin.bootstrap` | platform | Bootstrap نخستین مدیر شرکت |
| Platform | `platform.company_admin.manage` | platform | مدیریت/جایگزینی مدیر شرکت |
| Platform | `platform.aggregate_report.grant` | platform | صدور/لغو grant گزارش تجمیعی حسابداران منتخب |
| Platform | `platform.security_policy.manage` | platform | مدیریت سیاست کلی امنیت و MFA |
| Platform | `platform.mfa.account.manage` | platform | مدیریت عامل دوم حساب‌های منتخب |
| Platform | `platform.account_recovery.manage` | platform | اجرای بازیابی حساب با تفکیک وظایف |


قواعد غیرقابل‌واگذاری:
- `report.company_aggregate` قابل انتخاب در نقش سفارشی نیست؛ فقط نقش سیستمی `company_admin` آن را در baseline دارد و حسابداران منتخب از CompanyPermissionGrant مستقیم دریافت می‌کنند.
- `role.create/edit/deactivate/assign`، مجوزهای Platform، عملیات نهایی/ابطال، بازگشایی دوره، `settings.manage` و `user.manage` در نقش سفارشی قابل واگذاری نیستند.
- مدیر شعبه فقط مجوزهای عضویت branch-scope را دارد و هرگز مجوز انتساب نقش یا مدیریت عضویت شرکت را ندارد.
- هیچ wildcard، superuser bypass یا ارث‌بری ضمنی از نام نقش وجود ندارد.

## 17. ماتریس grants نقش‌های پایه

### 17.1 قرارداد خواندن ماتریس

- علامت «✓» یعنی Permission به‌صورت پایه در همان scope به نقش داده می‌شود؛ «—» یعنی داده نمی‌شود.
- تمام grants شعبه‌ای فقط با User فعال + CompanyMembership فعال + BranchMembership فعال + RoleAssignment معتبر در همان شعبه مؤثرند.
- grants شرکتی فقط با User فعال + CompanyMembership فعال + RoleAssignment شرکتی مؤثرند.
- CompanyMembership یا عنوان شغلی به‌تنهایی Permission ایجاد نمی‌کند.
- نقش‌های سیستمی immutable هستند؛ تغییر grants آن‌ها فقط با تغییر کد نسخه‌بندی‌شده و Migration/seed کنترل‌شده انجام می‌شود.
- Permissionهای branch-scope مربوط به اطلاعات پایه می‌توانند روی کاتالوگ مشترک شرکت اثر بگذارند؛ عملیات آن‌ها باید audit شود و از context شعبه معتبر آغاز شود.

### 17.2 نقش‌های پایه و grants

| Permission | company_admin | branch_manager | accountant | sales_operator | treasury_operator | approver |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| `dashboard.view` | — | ✓ | ✓ | ✓ | ✓ | ✓ |
| `journal.view` | — | ✓ | ✓ | — | — | ✓ |
| `journal.create` | — | — | ✓ | — | — | — |
| `journal.edit` | — | — | ✓ | — | — | — |
| `journal.approve` | — | — | — | — | — | ✓ |
| `journal.finalize` | — | — | — | — | — | — |
| `journal.void` | — | — | — | — | — | — |
| `invoice.sales.view` | — | ✓ | ✓ | ✓ | — | — |
| `invoice.sales.create` | — | — | ✓ | ✓ | — | — |
| `invoice.sales.edit` | —* | — | —* | —* | — | — |
| `invoice.sales.void` | — | — | — | — | — | — |
| `invoice.sales.edit.grant` | ✓ | — | — | — | — | — |
| `invoice.purchase.view` | — | ✓ | ✓ | — | — | — |
| `invoice.purchase.create` | — | — | ✓ | — | — | — |
| `invoice.purchase.edit` | — | — | — | — | — | — |
| `invoice.purchase.void` | — | — | — | — | — | — |
| `operation.view` | — | ✓ | ✓ | — | ✓ | — |
| `operation.create` | — | — | ✓ | — | ✓ | — |
| `operation.edit` | — | — | — | — | — | — |
| `operation.void` | — | — | — | — | — | — |
| `settlement.view` | — | ✓ | ✓ | — | ✓ | — |
| `settlement.create` | — | — | ✓ | — | ✓ | — |
| `report.view` | — | ✓ | ✓ | — | ✓ | — |
| `report.print` | — | ✓ | ✓ | — | ✓ | — |
| `report.company_aggregate` | ✓ | — | —* | — | — | — |
| `attachment.view` | — | ✓ | ✓ | ✓ | ✓ | ✓ |
| `attachment.upload` | — | ✓ | ✓ | ✓ | ✓ | — |
| `master.view` | ✓ | — | — | — | — | — |
| `master.branch.view` | — | ✓ | ✓ | ✓ | ✓ | ✓ |
| `master.branch.create` | — | — | ✓ | — | — | — |
| `master.branch.edit` | — | — | ✓ | — | — | — |
| `branch.manage` | ✓ | — | — | — | — | — |
| `master.deactivate` | ✓ | — | — | — | — | — |
| `fiscal_period.view` | ✓ | — | — | — | — | — |
| `fiscal_period.branch.view` | — | ✓ | ✓ | ✓ | ✓ | ✓ |
| `fiscal_period.close` | — | — | — | — | — | — |
| `fiscal_period.reopen` | — | — | — | — | — | — |
| `membership.company.view` | ✓ | — | — | — | — | — |
| `membership.company.invite` | ✓ | — | — | — | — | — |
| `membership.company.revoke` | ✓ | — | — | — | — | — |
| `membership.branch.view` | — | ✓ | — | — | — | — |
| `membership.branch.invite` | — | ✓ | — | — | — | — |
| `membership.branch.revoke` | — | ✓ | — | — | — | — |
| `role.view` | ✓ | — | — | — | — | — |
| `role.create` | ✓ | — | — | — | — | — |
| `role.edit` | ✓ | — | — | — | — | — |
| `role.deactivate` | ✓ | — | — | — | — | — |
| `role.assign` | ✓** | — | — | — | — | — |
| `settings.view` | ✓ | — | — | — | — | — |
| `settings.manage` | ✓ | — | — | — | — | — |
| `user.manage` | ✓ | — | — | — | — | — |

* حسابدار به‌صورت پیش‌فرض گزارش تجمیعی شرکت ندارد. مدیر ارشد سامانه کاربران منتخب را تعیین و با CompanyPermissionGrant مستقل و ممیزی‌شده این مجوز را صادر/لغو می‌کند. این grant هیچ دسترسی به جزئیات اسناد شعب دیگر ایجاد نمی‌کند.

** company_admin فقط می‌تواند نقش‌های پایه/سفارشی مجاز را در scope مجاز و در حد ceiling خود انتساب دهد. تعریف/تغییر مدیر شرکت در اختیار مدیر ارشد سامانه است؛ company_admin مجوز Platform ندارد.

### 17.3 قواعد ویژه نقش‌ها

**company_admin**
- scope شرکت؛ مدیریت عضویت شرکت/شعبه، نقش‌های سفارشی، تنظیمات کسب‌وکاری و گزارش تجمیعی.
- هیچ مجوز branch-document ندارد؛ برای عملیات شعبه‌ای باید جداگانه BranchMembership و RoleAssignment شعبه‌ای داشته باشد.
- نمی‌تواند خودش را به company_admin دیگر تبدیل کند یا مجوزهای Platform را واگذار کند.

**branch_manager**
- فقط در شعبه‌ای که عضویت فعال و نقش دارد.
- دعوت و لغو عضویت همان شعبه را انجام می‌دهد؛ دعوت نقش نمی‌دهد و لغو عضویت شعبه‌ای CompanyMembership را حذف نمی‌کند.
- مشاهده داشبورد، فاکتورهای شعبه، عملیات/تسویه و گزارش همان شعبه؛ بدون ثبت Journal، تأیید، قطعی‌سازی، ابطال یا اصلاح فاکتور فروش.
- حق ساخت/ویرایش نقش، انتساب نقش، مدیریت عضویت شرکت، گزارش تجمیعی یا تنظیمات شرکت ندارد.

**accountant**
- نقش شعبه‌ای برای ثبت و ویرایش اسناد حسابداری و فاکتورهای خرید/فروش و عملیات مالی/تسویه همان شعبه.
- نمی‌تواند سندی را که خودش ثبت کرده تأیید کند؛ در baseline هیچ `journal.approve` ندارد.
- اصلاح فاکتور فروش در baseline هیچ نقشی فعال نیست؛ فقط کاربر منتخب با BranchPermissionGrant مستقل می‌تواند آن را انجام دهد. صدور/لغو این grant در اختیار company_admin است. ابطال اسناد، قطعی‌سازی و بازگشایی دوره نیز مجوز جداگانه می‌خواهند.
- دسترسی گزارش تجمیعی فقط با grant مستقل حسابدار منتخب است.

**sales_operator**
- نقش شعبه‌ای محدود به فاکتور فروش و پیوست‌های مرتبط؛ ایجاد و مشاهده فاکتور فروش.
- مجوز اصلاح فاکتور فروش، ابطال، فاکتور خرید، ثبت دریافت/پرداخت، تسویه، Journal و گزارش مالی ندارد.

**treasury_operator**
- نقش شعبه‌ای برای مشاهده/ثبت عملیات دریافت و پرداخت و تخصیص تسویه در همان شعبه.
- دسترسی به فاکتورهای جزئی پیش‌فرض نیست؛ فقط شناسه/مانده لازم از Service مجاز ارائه می‌شود.
- ثبت/ویرایش Journal، اصلاح فاکتور، ابطال، تأیید و قطعی‌سازی ندارد؛ cross-branch allocation ممنوع است.

**approver**
- نقش شعبه‌ای مستقل و فقط برای مشاهده Journal و تأیید آن.
- نمی‌تواند Journalی را که خودش ایجاد کرده تأیید کند؛ شرط creator != approver در Service و تست enforce می‌شود.
- مجوز ثبت، ویرایش، قطعی‌سازی، ابطال، فاکتور، عملیات مالی، تسویه، عضویت یا مدیریت نقش ندارد.

### 17.4 سقف واگذاری و انتساب

1. ساخت نقش سفارشی فقط با `role.create` و تغییر آن فقط با `role.edit`؛ هر Permission انتخابی باید فعال، assignable و هم‌scope باشد.
2. مجموعه Permissionهای نقش سفارشی باید زیرمجموعه Permissionهای قابل واگذاری actor باشد؛ وجود Permission روی actor به‌تنهایی کافی نیست.
3. هیچ نقش پایه‌ای اجازه واگذاری `role.create/edit/deactivate/assign`، `report.company_aggregate`، `journal.approve/finalize/void`، `fiscal_period.close/reopen`، `settings.manage`، `user.manage` یا مجوزهای امنیتی را به نقش سفارشی ندارد.
4. `company_admin` می‌تواند نقش‌های پایه مجاز را در scope مجاز انتساب دهد، اما فقط پس از کنترل فهرست مجاز گیرنده، وضعیت عضویت، منع self-assignment و منع انتساب نقش company_admin.
5. `branch_manager` فقط می‌تواند دعوت/لغو عضویت شعبه خود را انجام دهد؛ هیچ RoleAssignment ایجاد یا تغییر نمی‌دهد.
6. نقش سفارشی نمی‌تواند نقش سیستمی یا Permission غیرقابل‌واگذاری را در بر گیرد؛ کپی grants نقش پایه راه دور زدن محدودیت نیست.
7. هر تغییر نقش/مجوز/انتساب باید audit before/after، actor، target، scope، timestamp و correlation id داشته باشد.
8. revoke/suspend نقش یا عضویت باید در درخواست بعدی فوراً مؤثر شود؛ cache مجوز در نسخه اول توصیه نمی‌شود.

## 18. سیاست امنیت حساب، MFA/OTP و بازیابی

- مالک سیاست MFA/OTP و بازیابی حساب، مدیر ارشد سامانه است.
- مدیر ارشد می‌تواند اختیارهای محدود را به کاربران منتخب تفویض کند؛ فقط مجوزهای Platform صریح، قابل لغو و ممیزی‌شده معتبرند.
- نقش‌های شرکتی مانند `company_admin` و `branch_manager` به‌صورت ضمنی اختیار تغییر سیاست MFA یا بازیابی حساب ندارند.
- مدیریت سیاست کلی، مدیریت وضعیت MFA یک حساب و بازیابی حساب، عملیات جدا با مجوزهای مجزا هستند.
- هیچ کاربری نباید بتواند MFA خودش را با همان مجوز ورود خاموش کند یا بازیابی حساب خودش را تأیید کند؛ تفکیک وظایف برای عملیات پرخطر الزامی است.
- بازیابی حساب نباید با تغییر مستقیم DB یا ارسال رمز خام انجام شود؛ token باید یک‌بارمصرف، زمان‌دار، محدود به هدف و غیرقابل استفاده مجدد باشد.
- تغییر سیاست، صدور/مصرف recovery token و بازنشانی عامل دوم باید AuditEvent مستقل داشته باشد.
- جزئیات فنی کانال OTP، اعتبار token، محدودیت تلاش و اجبار MFA در طراحی اجرایی تعیین می‌شود؛ مالک تصمیم سیاستی مدیر ارشد است.

## 19. ترتیب پیاده‌سازی پس از تصویب

1. ثبت تصمیم مالک محصول درباره این سند و موارد باز صریح.
2. تکمیل schema شامل BootstrapRecord و قید singleton Company/Bootstrap، سپس Migration فقط در شاخه اجرایی و پس از preflight داده.
3. seed نسخه‌بندی‌شده Permission catalog و نقش‌های پایه با grants همین ماتریس.
4. پیاده‌سازی command امن Bootstrap با تست‌های مثبت، منفی، تکرار و race-condition.
5. پیاده‌سازی انتساب حسابدار منتخب به `report.company_aggregate` به‌صورت grant مستقل و auditشده.
6. اجرای تست کامل identity/RBAC/branch isolation و Accounting regression در Sandbox.
7. بازبینی امنیتی و سپس PR اجرایی جدا؛ هیچ merge/deploy/Production migration خودکار از این سند نتیجه نمی‌شود.

