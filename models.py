




from django.db import models
from django.utils.translation import gettext_lazy as _
from oscar.apps.order.models import Order


class MoMoTransaction(models.Model):
    """
    Stores MTN MoMo payment transactions linked to Oscar Orders.
    """

    # ===============================
    # Status Constants
    # ===============================
    STATUS_PENDING = "pending"
    STATUS_SUCCESS = "success"
    STATUS_FAILED = "failed"
    STATUS_REJECTED = "rejected"
    STATUS_TIMEOUT = "timeout"

    STATUS_CHOICES = (
        (STATUS_PENDING, _("Pending")),
        (STATUS_SUCCESS, _("Success")),
        (STATUS_FAILED, _("Failed")),
        (STATUS_REJECTED, _("Rejected")),
        (STATUS_TIMEOUT, _("Timeout")),
    )

    # ===============================
    # Order Relationship
    # ===============================
    order = models.ForeignKey(
        Order,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="momo_transactions",
        help_text=_("Related Oscar order"),
    )

    # ===============================
    # MoMo Identifiers
    # ===============================
    request_id = models.CharField(
        max_length=64,
        unique=True,
        db_index=True,
        help_text=_("UUID sent to MTN as X-Reference-Id"),
    )

    external_id = models.CharField(
        max_length=100,
        db_index=True,
        null=True,
        blank=True,
        help_text=_("Your internal reference (usually order number)"),
    )

    financial_transaction_id = models.CharField(
        max_length=100,
        null=True,
        blank=True,
        help_text=_("Returned by MTN when payment is successful"),
    )

    # ===============================
    # Payment Details
    # ===============================
    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
    )

    currency = models.CharField(
        max_length=10,
        default="UGX",
    )

    phone_number = models.CharField(
        max_length=20,
        help_text=_("Customer MSISDN in international format"),
    )

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_PENDING,
        db_index=True,
    )

    # ===============================
    # Raw API Logging
    # ===============================
    momo_request = models.JSONField(
        null=True,
        blank=True,
        help_text=_("Full payload sent to MTN"),
    )

    momo_response = models.JSONField(
        null=True,
        blank=True,
        help_text=_("Full response received from MTN"),
    )

    # ===============================
    # Timestamps
    # ===============================
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    # ===============================
    # Meta
    # ===============================
    class Meta:
        ordering = ["-created_at"]
        verbose_name = _("MoMo Transaction")
        verbose_name_plural = _("MoMo Transactions")

    # ===============================
    # String Representation
    # ===============================
    def __str__(self):
        return f"MoMo {self.request_id} ({self.status})"

    # ===============================
    # Helper Methods
    # ===============================
    def mark_success(self, financial_transaction_id=None, response=None):
        self.status = self.STATUS_SUCCESS
        if financial_transaction_id:
            self.financial_transaction_id = financial_transaction_id
        if response:
            self.momo_response = response
        self.save(update_fields=["status", "financial_transaction_id", "momo_response", "updated_at"])

    def mark_failed(self, response=None):
        self.status = self.STATUS_FAILED
        if response:
            self.momo_response = response
        self.save(update_fields=["status", "momo_response", "updated_at"])

    def mark_rejected(self, response=None):
        self.status = self.STATUS_REJECTED
        if response:
            self.momo_response = response
        self.save(update_fields=["status", "momo_response", "updated_at"])

    def mark_timeout(self):
        self.status = self.STATUS_TIMEOUT
        self.save(update_fields=["status", "updated_at"])