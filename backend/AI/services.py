from openai import OpenAI
from django.conf import settings



client=OpenAI(api_key=settings.OPENAI_API_KEY)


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
        response=client.responses.create(model=settings.OPENAI_MODEL,input=prompt,)
        return response.output_text
    except Exception:
        return "Unable to generate product summary at this time."

