
# oscar_momo/payment.py

from decimal import Decimal
from oscar.apps.payment.models import Source, SourceType
from .models import MoMoTransaction

def record_momo_payment(order, reference_id):
    transaction = MoMoTransaction.objects.filter(request_id=reference_id).first()
    if not transaction:
        raise Exception(f"No MoMo transaction found for reference {reference_id}")

    transaction.order = order
    transaction.status = "success"
    transaction.save()

    source_type, _ = SourceType.objects.get_or_create(name="MTN MoMo")
    amount = Decimal(transaction.amount)

    source = Source(
        source_type=source_type,
        currency=transaction.currency,
        amount_allocated=amount,
        reference=transaction.request_id,
        order=order
    )
    source.save()
    return source