from django.db import models


class Order(models.Model):
    user=models.ForeignKey('accounts.User', on_delete=models.CASCADE)
    total_price=models.DecimalField(max_digits=10, decimal_places=2)
    created_at=models.DateTimeField(auto_now_add=True)
    id=models.AutoField(primary_key=True)
    

class OrderItem(models.Model):
    order=models.ForeignKey(Order, related_name='items', on_delete=models.CASCADE)
    product=models.ForeignKey('products.product', on_delete=models.CASCADE)
    quantity=models.PositiveIntegerField()
    price=models.DecimalField(max_digits=10, decimal_places=2)
    seller=models.ForeignKey('accounts.User', on_delete=models.CASCADE)
