from decimal import Decimal

from products.models import product
from rest_framework import serializers
from .models import CartUser, CartItem
from products.serializers import ProductSerializer


class CartItemSerializer(serializers.ModelSerializer):
    product=ProductSerializer(read_only=True)
    item_total=serializers.SerializerMethodField()
    class Meta:
        model=CartItem
        fields=['id','product','quantity','item_total']
    def get_item_total(self,obj) -> Decimal:
        return obj.product.price * obj.quantity

class CartUserSerializer(serializers.ModelSerializer):
    cart_items=CartItemSerializer( many=True,read_only=True)
    cart_total=serializers.SerializerMethodField()
    class Meta:
        model=CartUser
        fields=['id','cart_items','cart_total']
    def get_cart_total(self,obj) -> Decimal:
        total=0
        for item in obj.cart_items.all():
            total+=item.product.price * item.quantity
        return total

class AddToCartSerializer(serializers.Serializer):
    product_id=serializers.PrimaryKeyRelatedField(
        source='product',
        queryset=product.objects.all())
    quantity=serializers.IntegerField(min_value=1)

class UpdateCartItemSerializer(serializers.Serializer):
    quantity=serializers.IntegerField(min_value=1)