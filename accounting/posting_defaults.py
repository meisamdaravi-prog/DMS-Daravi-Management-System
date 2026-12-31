from .models import PostingDefaults

FIELDS=("receivable","payable","sales","purchases","input_tax","output_tax","expense")

def defaults_for(company=None):
    query=PostingDefaults.objects.all()
    if company: query=query.filter(company=company)
    config=query.select_related(*FIELDS).first()
    return {key:getattr(config,key) for key in FIELDS if getattr(config,key)} if config else {}
