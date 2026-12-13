from django import template
register = template.Library()
@register.filter
def money(value):
    try:
        return format(value, ',.2f').replace(',', ' ').replace('.', ',') + ' ₸'
    except (ValueError, TypeError):
        return '—'

@register.filter
def localize_label(value):
    from django.utils.translation import gettext
    return gettext(str(value))

from service.catalog_labels import catalog_label
register.filter("catalog_label", catalog_label)
