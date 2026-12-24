from django.http import JsonResponse
from django.views.decorators.http import require_GET

from shop.models import Order


@require_GET
def orders(request):
    return JsonResponse({"orders": [o.name for o in Order.objects.all()]})
