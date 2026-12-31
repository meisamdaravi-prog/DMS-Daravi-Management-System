# DMS Phase 1 — Version 21

## فارسی

این بسته پیش‌نمایش مدیریت مالی است. ورود و دسترسی عملیاتی تکمیل نشده‌اند و بسته برای انتشار عمومی آماده نیست.

راهنمای دوزبانه در پوشه `docs/bilingual` قرار دارد. فایل‌های PDF، TXT و HTML برای هر زبان، نمودار SVG ساختار فایل‌ها، نمودار روابط و فایل Mermaid همراه بسته هستند. راهنما شامل فرهنگ داده استخراج‌شده از مدل‌های فعلی است.

### زیرساخت هویت (مرحله A)

اپلیکیشن پایه `identity` و مدل سفارشی `identity.User` اضافه شده‌اند. احراز هویت استاندارد Django در تنظیمات فعال است؛ با این حال ورود/خروج، عضویت شرکت و شعبه، نقش‌ها، مجوزها و حفاظت مسیرهای حسابداری هنوز تکمیل نشده‌اند. این نسخه همچنان پیش‌نمایش توسعه است و برای انتشار عمومی آماده نیست. گزارش مرحله در `docs/identity-stage-a-fa.md` و سند طراحی در `docs/identity-access-design-fa.md` قرار دارد.

**پیش از اجرای Migration روی هر پایگاه دارای داده، ابتدا Migration plan و نسخه پشتیبان را بررسی کنید.**

### اجرای محلی

Python 3.12 و وابستگی‌های `requirements.txt` را آماده کنید.

```text
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo
python manage.py runserver 127.0.0.1:8000
```

فرمان seed_demo فقط برای پایگاه نمونه است. زبان را از بالای منو انتخاب کنید.

### آزمون و بازسازی راهنما

```text
python manage.py test accounting
python manage.py makemigrations --check --dry-run
python tools/maintenance_drill.py
python tools/build_manuals.py
```

برای چاپ HTML به PDF، ابزار `tools/render_manuals.cjs` به Node.js، بسته Playwright و مرورگر Chromium سازگار نیاز دارد. مسیر بسته و مرورگر را در متغیرهای محیطی DMS_PLAYWRIGHT_PATH و DMS_CHROME_PATH قرار دهید. خروجی در docs/bilingual ساخته می‌شود.

## English

This is a financial management preview. Operational identity and access are incomplete. The package is not ready for public deployment.

The bilingual guides are in `docs/bilingual`. The package contains PDF, TXT and HTML for each language, SVG file and database diagrams, a Mermaid relationship diagram and a data dictionary generated from the current models.

### Local start

Prepare Python 3.12 and install the dependencies in `requirements.txt`.

```text
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo
python manage.py runserver 127.0.0.1:8000
```

Use seed_demo only with a sample database. Choose the interface language above the menu.

### Tests and guide regeneration

```text
python manage.py test accounting
python manage.py makemigrations --check --dry-run
python tools/maintenance_drill.py
python tools/build_manuals.py
```

Printing HTML to PDF with `tools/render_manuals.cjs` requires Node.js, Playwright and a compatible Chromium browser. Set DMS_PLAYWRIGHT_PATH and DMS_CHROME_PATH to their paths. Output is written to docs/bilingual.

Company-entered names and document data remain in their original language. Preview preferences use the local-preview reference.
