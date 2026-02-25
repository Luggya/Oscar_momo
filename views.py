

from django.shortcuts import render, redirect
from django.views import View
from django.contrib import messages
from oscar.apps.checkout.views import PaymentDetailsView
from .services.momo import MoMoService
from .payment import record_momo_payment

class MoMoStartView(View):
    """Initiate MoMo payment before placing an order"""
    def post(self, request):
        basket = request.basket
        if not basket or basket.is_empty:
            messages.error(request, "Your basket is empty")
            return redirect("basket:summary")

        phone = request.POST.get("phone")
        if not phone:
            messages.error(request, "Phone number required")
            return redirect("checkout:payment-method")

        amount = basket.total_incl_tax
        service = MoMoService()

        try:
            response, reference_id = service.request_to_pay(amount, phone, basket.id)
        except Exception as e:
            messages.error(request, f"Cannot initiate payment: {str(e)}")
            return redirect("checkout:payment-method")

        # Save session only if request succeeded
        request.session["momo_reference"] = reference_id
        request.session["momo_phone"] = phone
        request.session["momo_amount"] = str(amount)

        return redirect("checkout:preview")


class MoMoWaitView(View):
    """Pending page with auto-refresh, polls MoMo API"""
    def get(self, request):
        reference_id = request.session.get("momo_reference")
        if not reference_id:
            messages.error(request, "No payment in progress")
            return redirect("basket:summary")

        service = MoMoService()
        try:
            response = service.check_payment_status(reference_id)
        except Exception:
            # Cannot reach MoMo API → keep waiting
            return render(request, "momo/pending.html")

        status = response.json().get("status")
        if status == "SUCCESSFUL":
            return redirect("checkout:preview")
        elif status in ["FAILED", "REJECTED"]:
            return render(request, "momo/failed.html")
        else:
            # Still pending
            return render(request, "momo/pending.html")


