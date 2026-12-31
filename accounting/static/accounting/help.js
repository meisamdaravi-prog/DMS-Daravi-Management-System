(() => {
  const button = document.getElementById("help-start");
  const dialog = document.getElementById("help-dialog");
  if (!button || !dialog) return;
  const path = location.pathname;
  let steps = [
    ["داشبورد", "از منوی کنار صفحه به بخش‌های حسابداری دسترسی دارید."],
    ["خلاصه مالی", "تعداد اسناد در انتظار تأیید و اسناد قطعی در این صفحه دیده می‌شود."]
  ];
  if (path.includes("catalog")) steps = [
    ["اطلاعات پایه", "ابتدا نوع اطلاعات مانند شرکت، شعبه، سال مالی یا حساب را انتخاب کنید."],
    ["تعریف جدید", "از صفحه فهرست، افزودن را انتخاب کنید و فرم را تکمیل کنید."],
    ["تاریخ", "تاریخ‌ها را به شکل سال/ماه/روز شمسی وارد کنید."]
  ];
  else if (path.includes("operations")) steps = [
    ["عملیات مالی", "نوع عملیات و دوره مالی را انتخاب کنید."],
    ["اطلاعات", "طرف حساب، کالا یا مبلغ و حساب‌های مرتبط را تکمیل کنید."],
    ["سند مرتبط", "پس از ثبت، سند حسابداری مرتبط در انتظار تأیید خواهد بود."]
  ];
  else if (path.includes("journals")) steps = [
    ["اسناد حسابداری", "از فهرست، شماره سند را برای مشاهده جزئیات انتخاب کنید."],
    ["تأیید", "سند ثبت‌شده پس از تأیید در دفاتر رسمی ظاهر می‌شود."],
    ["تاریخچه", "رویدادها و پیوست‌ها در پایین جزئیات سند نمایش داده می‌شوند."]
  ];
  else if (path.includes("reports") || path.includes("balance") || path.includes("statements")) steps = [
    ["فیلتر گزارش", "سال مالی و در صورت نیاز شعبه را انتخاب کنید."],
    ["نمایش", "دکمه نمایش را برای محاسبه گزارش انتخاب کنید."],
    ["چاپ", "از چاپ می‌توانید نسخه PDF گزارش را نیز ذخیره کنید."]
  ];
  if (document.documentElement.lang === "en") {
    steps = steps.map(step => step.map(text => window.DMS_EN[text] || text));
  }
  let index = 0;
  const title = dialog.querySelector("[data-help-title]");
  const text = dialog.querySelector("[data-help-text]");
  const count = dialog.querySelector("[data-help-count]");
  const prev = dialog.querySelector("[data-help-prev]");
  const next = dialog.querySelector("[data-help-next]");
  function render() {
    title.textContent = steps[index][0]; text.textContent = steps[index][1];
    count.textContent = (index + 1) + " / " + steps.length;
    prev.disabled = index === 0;
    next.textContent = index === steps.length - 1 ? (document.documentElement.lang === "en" ? "Finish" : "پایان") : (document.documentElement.lang === "en" ? "Next" : "بعدی");
  }
  button.addEventListener("click", () => { index = 0; render(); dialog.showModal(); });
  prev.addEventListener("click", () => { if (index > 0) index--; render(); });
  next.addEventListener("click", () => {
    if (index === steps.length - 1) dialog.close(); else { index++; render(); }
  });
  dialog.querySelector("[data-help-close]").addEventListener("click", () => dialog.close());
})();
