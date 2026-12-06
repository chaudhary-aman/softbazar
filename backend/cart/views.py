from django.shortcuts import render
from django.http import JsonResponse
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from backend.cart.models import CartItem, CartUser

class CartView(APIView):
    permission_classes=[IsAuthenticated]
    def get(self,request):
        cart,created=CartUser.objects.get_or_create(user=request.user)
        return JsonResponse({'cart_id': cart.id, 'user_id': request.user.id, 'created': created})



class AddToCartView(APIView):
    permission_classes=[IsAuthenticated]
    def post(self,request):
        cart,created=CartUser.objects.get_or_create(user=request.user)
        serializer=AddToCartSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        product=serializer.validated_data['product']
        quantity=serializer.validated_data['quantity']
        cart_item,created=CartItem.objects.get_or_create(user=requested.user)
        cart_item,created=CartItem.objects.get_or_create(cart=cart,product=product)
        if not created:
            cart_item.quantity+=quantity
            cart_item.save()
            return JsonResponse({'message': 'Product added to cart successfully.'})
        