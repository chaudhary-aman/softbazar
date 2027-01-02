from drf_spectacular.utils import extend_schema, extend_schema_view
from config.api_schema import MessageSerializer

from django.http import JsonResponse
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from .models import CartItem, CartUser
from .serializer import (
    AddToCartSerializer,
    UpdateCartItemSerializer,
    CartItemSerializer,
    CartUserSerializer
)
from django.shortcuts import get_object_or_404
from django.db import transaction

@extend_schema_view(get=extend_schema(responses=CartUserSerializer))
class CartView(APIView):
    permission_classes=[IsAuthenticated]
    def get(self,request):
        cart,created=CartUser.objects.get_or_create(user=request.user)

        serializer=CartUserSerializer(cart)
        return JsonResponse(serializer.data,safe=False)





@extend_schema_view(post=extend_schema(request=AddToCartSerializer, responses=MessageSerializer))
class AddToCartView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = AddToCartSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        product = serializer.validated_data['product']
        quantity = serializer.validated_data['quantity']

        with transaction.atomic():
            cart, created = CartUser.objects.get_or_create(
                user=request.user
            )

            cart_item = CartItem.objects.filter(
                cart=cart,
                product=product
            ).first()

            current_quantity = cart_item.quantity if cart_item else 0
            new_quantity = current_quantity + quantity

            if new_quantity > product.stock:
                return JsonResponse(
                    {'error': 'Insufficient stock for the requested quantity.'},
                    status=400
                )

            if cart_item:
                cart_item.quantity = new_quantity
                cart_item.save(update_fields=['quantity'])
            else:
                CartItem.objects.create(
                    cart=cart,
                    product=product,
                    quantity=quantity
                )

        return JsonResponse(
            {'message': 'Product added to cart successfully.'},
            status=200
        )

@extend_schema_view(patch=extend_schema(request=UpdateCartItemSerializer, responses=MessageSerializer))
class UpdateCartItemView(APIView):
    permission_classes=[IsAuthenticated]
    def patch(self,request,item_id):
        serializer=UpdateCartItemSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        quantity=serializer.validated_data['quantity']
        cart_item=get_object_or_404(CartItem,id=item_id,cart__user=request.user)
        if quantity>cart_item.product.stock:
            return JsonResponse({'error': 'Insufficient stock for the requested quantity.'}, status=400)
        cart_item.quantity=quantity
        cart_item.save()
        return JsonResponse({'message': 'Cart item updated successfully.'})

@extend_schema_view(delete=extend_schema(responses=MessageSerializer))
class DeleteCartItemView(APIView):
    permission_classes=[IsAuthenticated]
    def delete(self,request,item_id):
        cart_item=get_object_or_404(CartItem,id=item_id,cart__user=request.user)
        cart_item.delete()
        return JsonResponse({'message': 'Cart item deleted successfully.'})