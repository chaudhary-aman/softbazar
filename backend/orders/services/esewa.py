
import base64
import hashlib
import hmac
import uuid
from decimal import Decimal,InvalidOperation
from django.conf import settings
import requests


def generate_payment_reference():
    return str(uuid.uuid4())


def generate_esewa_signature(total_amount, transaction_uuid, product_code):

    message = (
        f"total_amount={total_amount},"
        f"transaction_uuid={transaction_uuid},"
        f"product_code={product_code}"
    )

    signature = hmac.new(
        settings.ESEWA_SECRET_KEY.encode("utf-8"),
        message.encode("utf-8"),
        hashlib.sha256
    ).digest()

    return base64.b64encode(signature).decode("utf-8")


def verify_esewa_response_signature(response_data):

    signed_field_names = response_data.get("signed_field_names")
    received_signature = response_data.get("signature")

    if not signed_field_names or not received_signature:
        return False

    fields = signed_field_names.split(",")

    required_fields = {
        "status",
        "total_amount",
        "transaction_uuid",
        "product_code",
        "signed_field_names",
    }

    if not required_fields.issubset(set(fields)):
        return False

    if len(fields) != len(set(fields)):
        return False

    try:
        message = ",".join(
            f"{field}={response_data[field]}"
            for field in fields
        )
    except KeyError:
        return False

    expected_signature = base64.b64encode(
        hmac.new(
            settings.ESEWA_SECRET_KEY.encode("utf-8"),
            message.encode("utf-8"),
            hashlib.sha256
        ).digest()
    ).decode("utf-8")

    return hmac.compare_digest(
        expected_signature,
        received_signature
    )


def build_esewa_payment_form(payment, success_url, failure_url):

    if not payment.pid:
        raise ValueError("Payment reference is missing")

    amount = Decimal(payment.amount).quantize(Decimal("0.01"))
    amount_string = format(amount, ".2f")

    product_code = settings.ESEWA_PRODUCT_CODE

    signed_field_names = "total_amount,transaction_uuid,product_code"

    signature = generate_esewa_signature(
        amount_string,
        payment.pid,
        product_code
    )

    return {
        "amount": amount_string,
        "tax_amount": "0.00",
        "total_amount": amount_string,
        "transaction_uuid": payment.pid,
        "product_code": product_code,
        "product_service_charge": "0.00",
        "product_delivery_charge": "0.00",
        "success_url": success_url,
        "failure_url": failure_url,
        "signed_field_names": signed_field_names,
        "signature": signature,
    }


def verify_esewa_transaction(payment):

    response = requests.get(
        settings.ESEWA_STATUS_URL,
        params={
            "product_code": settings.ESEWA_PRODUCT_CODE,
            "total_amount": format(
                Decimal(payment.amount).quantize(Decimal("0.01")),
                ".2f"
            ),
            "transaction_uuid": payment.pid,
        },
        timeout=15
    )

    response.raise_for_status()

    return response.json()

def normalize_esewa_amount(value):
    try:
        amount = Decimal(str(value).replace(",", ""))

        if not amount.is_finite() or amount < 0:
            raise ValueError("Invalid payment amount")

        return amount.quantize(Decimal("0.01"))

    except (InvalidOperation, ValueError):
        raise ValueError("Invalid payment amount")