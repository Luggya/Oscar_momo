

# oscar_momo/services/momo.py

import uuid
import logging
import requests
from datetime import timedelta
from django.conf import settings
from django.utils import timezone
from oscar_momo.models import MoMoTransaction

logger = logging.getLogger(__name__)

class MoMoService:
    TOKEN_EXPIRY_MARGIN = 50  # seconds before expiry
    REQUEST_TIMEOUT = 30

    def __init__(self):
        self.base_url = settings.MOMO_BASE_URL
        self.subscription_key = settings.MOMO_SUBSCRIPTION_KEY
        self.api_user = settings.MOMO_API_USER_ID
        self.api_key = settings.MOMO_API_KEY
        self.environment = settings.MOMO_TARGET_ENV
        self.momo_currency = settings.MOMO_CURRENCY 
        
        self._token = None
        self._token_expiry = None

    # ----------------------
    # TOKEN MANAGEMENT
    # ----------------------
    def _fetch_token(self):
        url = f"{self.base_url}/collection/token/"
        response = requests.post(
            url,
            headers={"Ocp-Apim-Subscription-Key": self.subscription_key},
            auth=(self.api_user, self.api_key),
            timeout=self.REQUEST_TIMEOUT
        )
        if response.status_code != 200:
            logger.error("Token fetch failed: %s", response.text)
            raise Exception("Failed to obtain MTN token")

        data = response.json()
        self._token = data["access_token"]
        expires_in = int(data.get("expires_in", 3600))
        self._token_expiry = timezone.now() + timedelta(seconds=expires_in)
        logger.info("New MTN token acquired")

    def ensure_token(self):
        if not self._token or not self._token_expiry or timezone.now() >= self._token_expiry - timedelta(seconds=self.TOKEN_EXPIRY_MARGIN):
            self._fetch_token()
        return self._token

    # ----------------------
    # SAFE REQUEST WRAPPER
    # ----------------------
    def _safe_request(self, method, url, headers=None, json=None):
        token = self.ensure_token()
        headers = headers or {}
        headers["Authorization"] = f"Bearer {token}"

        response = requests.request(
            method, url, headers=headers, json=json, timeout=self.REQUEST_TIMEOUT
        )

        if response.status_code == 401:
            logger.warning("Token expired. Retrying...")
            self._fetch_token()
            headers["Authorization"] = f"Bearer {self._token}"
            response = requests.request(
                method, url, headers=headers, json=json, timeout=self.REQUEST_TIMEOUT
            )
        return response

    # ----------------------
    # REQUEST TO PAY
    # ----------------------
    def request_to_pay(self, amount, phone, external_id, currency="UGX"):
        reference_id = str(uuid.uuid4())
        url = f"{self.base_url}/collection/v1_0/requesttopay"

        headers = {
            "X-Reference-Id": reference_id,
            "X-Target-Environment": self.environment,
            "Ocp-Apim-Subscription-Key": self.subscription_key,
            "Content-Type": "application/json",
        }

        payload = {
            "amount": str(amount),
            "currency": self.momo_currency,
            "externalId": str(external_id),
            "payer": {"partyIdType": "MSISDN", "partyId": phone},
            "payerMessage": "Payment for order",
            "payeeNote": "Oscar Order Payment",
        }

        response = self._safe_request("POST", url, headers=headers, json=payload)

        MoMoTransaction.objects.create(
            order=None,
            request_id=reference_id,
            external_id=str(external_id),
            amount=amount,
            currency=currency,
            phone_number=phone,
            status="pending",
            momo_request=payload,
            momo_response=response.text,
        )

        if response.status_code not in [200, 202]:
            raise Exception(f"RequestToPay failed: {response.text}")

        return response, reference_id

    # ----------------------
    # CHECK PAYMENT STATUS
    # ----------------------
    def check_payment_status(self, reference_id):
        url = f"{self.base_url}/collection/v1_0/requesttopay/{reference_id}"
        headers = {
            "X-Target-Environment": self.environment,
            "Ocp-Apim-Subscription-Key": self.subscription_key,
        }

        response = self._safe_request("GET", url, headers=headers)
        if response.status_code != 200:
            raise Exception(f"Failed to check payment status: {response.text}")

        data = response.json()
        transaction = MoMoTransaction.objects.filter(request_id=reference_id).first()
        if transaction:
            momo_status = data.get("status")
            if momo_status == "SUCCESSFUL":
                transaction.status = "success"
            elif momo_status in ["FAILED", "REJECTED"]:
                transaction.status = "failed"
            else:
                transaction.status = "pending"
            transaction.momo_response = data
            transaction.save()

        return response