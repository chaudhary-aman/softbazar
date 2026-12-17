from django.shortcuts import render
from rest_framework.views import APIView,status
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.db import transaction

from cart.models import CartUser
from products.models import product
from .models import Order, OrderItem
from .serializer import OrderSerializer, OrderItemSerializer
from django.shortcuts import get_object_or_404
from decimal import Decimal

class CheckOutView(APIView):
    permission_classes=[IsAuthenticated]
    def post(self,request):
        cart=get_object_or_404(CartUser,user=request.user)
        cart_items=cart.cart_items.select_related('product').all()
        if not cart_items:
            return Response({'error': 'Cart is empty.'}, status=status.HTTP_400_BAD_REQUEST)
           
        with transaction.atomic():
            locked_products=list(product.objects.select_for_update().
                                 filter(id__in=[item.product.id for item in cart_items]).order_by('id'))
            product_dict={p.id:p for p in locked_products}
            for item in cart_items:
                locked_product=product_dict[item.product.id]
                if item.quantity>locked_product.stock:
                    return Response({'error': f'Insufficient stock for {locked_product.name}.'}, status=status.HTTP_400_BAD_REQUEST)
            total_price=Decimal('0.00')
            for item in cart_items:
                locked_product=product_dict[item.product.id]
                total_price+=locked_product.price*item.quantity
            order=Order.objects.create(user=request.user,total_price=total_price)
            for item in cart_items:
                locked_product=product_dict[item.product.id]
                OrderItem.objects.create(
                    order=order,
                    product=locked_product,
                    quantity=item.quantity,
                    price=locked_product.price,
                    seller=locked_product.seller
                )
                locked_product.stock-=item.quantity
                locked_product.save()
            cart.cart_items.all().delete()

        
               




