

from oscar.apps.checkout.views import PaymentDetailsView as CorePaymentDetailsView
from django.core.exceptions import ValidationError
from oscar.apps.payment.models import Source, SourceType
from oscar_momo.services.momo import MoMoService
from oscar_momo.models import MoMoTransaction


class PaymentDetailsView(CorePaymentDetailsView):

    def handle_payment(self, order_number, total, **kwargs):

        reference_id = self.request.session.get("momo_reference")

        if not reference_id:
            raise ValidationError("No MTN MoMo session found.")

        service = MoMoService()

        try:
            response = service.check_payment_status(reference_id)
        except Exception:
            raise ValidationError("Cannot connect to MTN API.")

        status = response.json().get("status")

        if status != "SUCCESSFUL":
            raise ValidationError("Payment not successful.")

        # Add payment source to Oscar
        source_type, _ = SourceType.objects.get_or_create(name="MTN MoMo")

        self.add_payment_source(
            Source(
                source_type=source_type,
                currency=total.currency,
                amount_allocated=total.incl_tax,
                reference=reference_id
            )
        )

        # Update your MoMoTransaction
        transaction = MoMoTransaction.objects.filter(
            request_id=reference_id
        ).first()

        if transaction:
            transaction.status = "success"
            transaction.save()

        # Clear session
        self.request.session.pop("momo_reference", None)