from drf_spectacular.utils import extend_schema, extend_schema_view
from config.api_schema import SummaryResponseSerializer
from django.shortcuts import render, get_object_or_404
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework import status
from rest_framework.response import Response

from products.models import product
from .services import generate_product_summary, SummaryUnavailable

@extend_schema_view(get=extend_schema(responses=SummaryResponseSerializer))
class ProductSummaryView(APIView):
    permission_classes=[IsAuthenticated]

    def get(self,request,product_id):
        product_obj=get_object_or_404(
            product,
            id=product_id
        )
        try:
            summary=generate_product_summary(product_obj)
        except SummaryUnavailable:
            return Response(
                {'error':"AI is currently unavailable"},
                status=status.HTTP_503_SERVICE_UNAVAILABLE
            )
        return Response(
            {
            'product_id':product_obj.id,
            'summary':summary,
            'product_name':product_obj.name,
            },
            status=status.HTTP_200_OK
        )
