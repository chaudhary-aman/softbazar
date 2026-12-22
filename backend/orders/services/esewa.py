import base64
import hashlib
import hmac
import uuid
from decimal import Decimal
from django.conf import settings

def generate_payment_reference():
    return str(uuid.uuid4())

def generate_esewa_signature(total_amount,transaction_uuid,product_code):
    message=(
        f"total_amount"={total_amount}
    )