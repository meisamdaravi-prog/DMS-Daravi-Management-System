from django.urls import path
from . import views

app_name = "accounting"
urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("journals/", views.journal_list, name="journals"),
    path("journals/<int:pk>/", views.journal_detail, name="journal_detail"),
    path("trial-balance/", views.trial_balance, name="trial_balance"),
    path("operations/", views.operations, name="operations"),
    path("operations/<int:pk>/", views.operation_detail, name="operation_detail"),
]

from . import form_views
urlpatterns += [
    path("operations/new/", form_views.operation_create, name="operation_create"),
    path("journals/new/", form_views.journal_create, name="journal_create"),
    path("journals/<int:pk>/transition/", form_views.journal_transition, name="journal_transition"),
]

from . import report_views
urlpatterns += [
    path("reports/", report_views.financial_report, name="financial_report"),
    path("attachments/<int:pk>/", report_views.attachment_download, name="attachment_download"),
    path("attachments/add/<str:kind>/<int:pk>/", report_views.attachment_add, name="attachment_add"),
    path("journals/<int:pk>/correct/", report_views.correction_create, name="correction_create"),
]

urlpatterns += [path("statements/", report_views.financial_statements, name="statements")]
urlpatterns += [path("company-aggregate/", report_views.company_aggregate, name="company_aggregate_report")]

from . import master_views
urlpatterns += [
    path("catalog/", master_views.catalog_home, name="catalog_home"),
    path("catalog/<str:key>/", master_views.catalog_list, name="catalog_list"),
    path("catalog/<str:key>/new/", master_views.catalog_edit, name="catalog_create"),
    path("catalog/<str:key>/<int:pk>/", master_views.catalog_edit, name="catalog_edit"),
]

from . import revision_views
urlpatterns += [
    path("journals/<int:pk>/edit/", revision_views.journal_edit, name="journal_edit"),
    path("void/<str:kind>/<int:pk>/", revision_views.document_void, name="document_void"),
    path("operations/<int:pk>/allocate/", revision_views.settlement_add, name="settlement_add"),
]

urlpatterns += [path("operations/<int:pk>/edit/", revision_views.operation_edit, name="operation_edit")]

from . import journal_composer
urlpatterns += [
    path("journal-compose/", journal_composer.compose, name="journal_compose"),
    path("journals/<int:pk>/compose/", journal_composer.compose, name="journal_compose_edit"),
]

from . import invoice_views
urlpatterns += [
    path("invoices/new/", invoice_views.invoice_compose, name="invoice_compose"),
    path("invoices/<int:pk>/edit/", invoice_views.invoice_compose, name="invoice_edit"),
]

from . import print_views
urlpatterns += [
    path("print/journal/<int:pk>/", print_views.journal_print, name="journal_print"),
    path("print/operation/<int:pk>/", print_views.operation_print, name="operation_print"),
]

from . import center_views
urlpatterns += [path("report-center/", center_views.center, name="report_center")]

from . import report_print, master_delete
urlpatterns += [
    path("report-center/print/", report_print.print_center, name="report_center_print"),
    path("catalog/<str:key>/<int:pk>/delete/", master_delete.confirm_delete, name="catalog_delete"),
]

from . import closing_views
urlpatterns += [path("close/<str:kind>/<int:pk>/", closing_views.close, name="close_period")]

urlpatterns += [path("opening/", journal_composer.compose, {"opening":True}, name="opening")]

from . import default_views
urlpatterns += [
    path("posting-settings/", default_views.posting_settings, name="posting_settings"),
    path("chart-template/", default_views.chart_install, name="chart_install"),
]

from . import reconciliation_view
urlpatterns += [path("reconciliation/", reconciliation_view.reconciliation_page, name="reconciliation")]

from .appearance import save_appearance
from .appearance import appearance_page
urlpatterns += [path("appearance/",save_appearance,name="save_appearance"),
                path("appearance/settings/",appearance_page,name="appearance_settings")]

from . import setup_views
urlpatterns += [path("setup/",setup_views.setup_checklist,name="setup_checklist")]

from . import aging_view
urlpatterns += [path("invoice-balances/",aging_view.balances_page,name="invoice_balances")]

from .language_views import choose_language
urlpatterns += [path("language/<str:code>/",choose_language,name="choose_language")]

from .guide_views import guide
urlpatterns += [path("guide/<str:lang>/<str:format>/",guide,name="guide")]
