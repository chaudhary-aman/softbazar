from decimal import Decimal
from .models import Order, OrderItem
from rest_framework import serializers
from products.serializers import ProductSerializer

class OrderItemSerializer(serializers.ModelSerializer):
    product=ProductSerializer(read_only=True)
    item_total=serializers.SerializerMethodField()
    class Meta:
        model = OrderItem
        fields = ['id', 'product', 'quantity', 'price', 'seller','item_total']
    def get_item_total(self, obj) -> Decimal:
        return obj.quantity * obj.price

class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    class Meta:
        model = Order
        fields = ['id', 'user', 'total_price', 'created_at', 'items']
    

class PaymentInitiationSerializer(serializers.Serializer):
    order_id=serializers.IntegerField(min_value=1)