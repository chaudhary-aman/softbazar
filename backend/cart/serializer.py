
from products.models import product
from rest_framework import serializers
from .models import CartUser, CartItem
from products.serializers import ProductSerializer

class CartItemSerializer(serializers.ModelSerializer):
    product=ProductSerializer(read_only=True)
    class Meta:
        model=CartItem
        fields=['id','product','quantity']
class CartUserSerializer(serializers.ModelSerializer):
    cart_items=CartItemSerializer( many=True,read_only=True)
    class Meta:
        model=CartUser
        fields=['id','cart_items']

class AddToCartSerializer(serializers.Serializer):
    product_id=serializers.PrimaryKeyRelatedField(
        source='product',
        queryset=product.objects.all())
    quantity=serializers.IntegerField(min_value=1)

class UpdateCartItemSerializer(serializers.Serializer):
    quantity=serializers.IntegerField(min_value=1)