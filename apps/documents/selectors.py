from django.db.models import Count

from .models import CATEGORY_CHOICES, Document


def section_counts(user):
    counts = dict(
        Document.objects.filter(owner=user, processed=True)
        .values("category")
        .annotate(n=Count("id"))
        .values_list("category", "n")
    )
    return [{"key": k, "label": label, "count": counts.get(k, 0)} for k, label in CATEGORY_CHOICES]


def _fmt(v):
    if v is None:
        return ""
    if isinstance(v, (list, tuple)):
        return ", ".join(str(x) for x in v)
    if isinstance(v, dict):
        return "; ".join(f"{k}: {x}" for k, x in v.items())
    return str(v)


def section_table(user, category):
    docs = list(Document.objects.filter(owner=user, category=category).select_related("folder", "email"))
    columns = []
    for d in docs:
        for key in d.data or {}:
            if key not in columns:
                columns.append(key)
    rows = [{"doc": d, "values": [_fmt((d.data or {}).get(c)) for c in columns]} for d in docs]
    return columns, rows
