# معماری پیش‌نمایش
پروژه یک برنامه Django با ماژول حسابداری است. مدل‌ها در accounting/models.py و منطق ثبت سند در services.py قرار دارند. عملیات مالی در operations.py و اصلاحات در corrections.py پیاده شده‌اند.

```mermaid
erDiagram
  Company ||--o{ Branch : has
  FiscalYear ||--o{ FiscalPeriod : contains
  Branch ||--o{ Journal : owns
  FiscalYear ||--o{ Journal : numbers
  Journal ||--|{ JournalLine : contains
  Account ||--o{ JournalLine : posts
  Detail ||--o{ JournalLine : identifies
  FinancialDocument ||--o{ Journal : generates
  FinancialDocument ||--o{ InvoiceLine : contains
  FinancialDocument ||--o{ Allocation : settles
  Journal ||--o{ Journal : corrected_by
```

گزارش‌ها فقط سطرهای اسناد تأییدشده و قطعی را لحاظ می‌کنند. تاریخ مالی مستقل از زمان ثبت است. اصلاح سند قطعی به صورت سند جدید مابه‌التفاوت ثبت می‌شود.

## وضعیت آزمون
آزمون‌های خودکار با SQLite اجرا شده‌اند. رفتار هم‌زمانی و قفل‌های PostgreSQL هنوز آزموده نشده است. داده‌های پیوست در پیش‌نمایش در پوشه media ذخیره می‌شوند. پشتیبان‌گیری و بازیابی عملیاتی و آزمون بازآوری در مرحله بعد باید تکمیل شوند.
