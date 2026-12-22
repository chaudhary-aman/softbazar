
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

class CartView(APIView):
    permission_classes=[IsAuthenticated]
    def get(self,request):
        cart,created=CartUser.objects.get_or_create(user=request.user)
        return JsonResponse({'cart_id': cart.id, 'user_id': request.user.id, 'created': created})




class AddToCartView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = AddToCartSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        product = serializer.validated_data['product']
        quantity = serializer.validated_data['quantity']

        cart, cart_created = CartUser.objects.get_or_create(
            user=request.user
        )

        cart_item, item_created = CartItem.objects.get_or_create(
            cart=cart,
            product=product,
            defaults={'quantity': quantity}
        )

        if item_created:
            new_quantity = quantity
        else:
            new_quantity = cart_item.quantity + quantity

        if new_quantity > product.stock:
            return JsonResponse(
                {'error': 'Insufficient stock for the requested quantity.'},
                status=400
            )

        if not item_created:
            cart_item.quantity = new_quantity
            cart_item.save()

        return JsonResponse(
            {'message': 'Product added to cart successfully.'},
            status=200
        )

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

class DeleteCartItemView(APIView):
    permission_classes=[IsAuthenticated]
    def delete(self,request,item_id):
        cart_item=get_object_or_404(CartItem,id=item_id,cart__user=request.user)
        cart_item.delete()
        return JsonResponse({'message': 'Cart item deleted successfully.'})