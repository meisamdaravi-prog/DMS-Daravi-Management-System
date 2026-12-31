from django.http import StreamingHttpResponse
from django.shortcuts import render
from django.template.loader import render_to_string
from .center_views import CenterForm
from .report_center import run_report
from .models import Company, Branch
from identity.access import request_active_branch

def print_center(request):
    form=CenterForm(request.GET)
    branch=request_active_branch(request)
    if branch is not None:
        form.fields["branch"].queryset=Branch.objects.filter(pk=branch.pk)
    if not form.is_valid():
        return render(request,"accounting/center.html",{"form":form,"columns":[]},status=400)
    try:
        data=form.cleaned_data
        if branch is not None:
            data["branch"]=branch
        columns,rows=run_report(**data)
    except ValueError as exc:
        form.add_error(None,str(exc))
        return render(request,"accounting/center.html",{"form":form,"columns":[]},status=400)
    context={"columns":columns,"company":Company.objects.first(),"year":form.cleaned_data["year"],
             "title":dict(form.fields["mode"].choices)[form.cleaned_data["mode"]]}
    def stream():
        yield render_to_string("accounting/report_print_head.html",context)
        for row in rows:
            yield render_to_string("accounting/report_print_row.html",{"row":row})
        yield "</tbody></table></body></html>"
    return StreamingHttpResponse(stream(),content_type="text/html; charset=utf-8")
