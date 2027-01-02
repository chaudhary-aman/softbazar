from openai import OpenAI
from django.conf import settings
import requests


class SummaryUnavailable(Exception):
    pass


def generate_product_summary(product):
    prompt=f"""
    You are an AI shopping assistant for SoftBazar.

    Generate a concise and attractive product summary
    using the following product information.

    Product name: {product.name}
    Description: {product.description}
    Price: {product.price}
    Category: {product.category.name}
    Available stock: {product.stock}

    Requirements:
    - Write 3-5 sentences.
    - Highlight the product's actual features and benefits.
    - Do not invent specifications or features.
    - Do not make claims that are not supported by the information.
    - If information is missing, do not assume it.
    """
    try:
        response=requests.post(
            f"{settings.OLLAMA_BASE_URL}/api/generate",
            json={
                "model":settings.OLLAMA_MODEL,
                "prompt":prompt,
                "stream":False
            },
            timeout=120
        )
        response.raise_for_status()
        summary = response.json()["response"]
        if not isinstance(summary, str) or not summary.strip():
            raise ValueError("Empty summary")
        return summary
    
    except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
        raise SummaryUnavailable from exc

