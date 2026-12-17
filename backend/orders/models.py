from django.db import models


class Order(models.Model):
    user=models.ForeignKey('accounts.User', on_delete=models.CASCADE)
    total_price=models.DecimalField(max_digits=10, decimal_places=2)
    created_at=models.DateTimeField(auto_now_add=True)
    id=models.AutoField(primary_key=True)
    status = models.CharField(
    max_length=20,
    choices=[
        ('pending_payment', 'Pending Payment'),
        ('paid', 'Paid'),
        ('cancelled', 'Cancelled'),
    ],
    default='pending_payment'
)
    

class OrderItem(models.Model):
    order=models.ForeignKey(Order, related_name='items', on_delete=models.CASCADE)
    product=models.ForeignKey('products.product', on_delete=models.CASCADE)
    quantity=models.PositiveIntegerField()
    price=models.DecimalField(max_digits=10, decimal_places=2)
    seller=models.ForeignKey('accounts.User', on_delete=models.CASCADE)

class Payment(models.Model):
    order=models.ForeignKey(Order, related_name='payments', on_delete=models.CASCADE)
    payment_status = (
        ('initiated', 'Initiated'),
        ('pending', 'Pending'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
        ('refunded', 'Refunded'),
        ('expired', 'Expired'),
        ('cancelled', 'Cancelled'),
    )
    pid=models.CharField(max_length=100, blank=True, null=True,unique=True)
    transaction_id=models.CharField(max_length=100, blank=True, null=True,unique=True)
    amount=models.DecimalField(max_digits=10, decimal_places=2)
    status=models.CharField(max_length=20, choices=payment_status, default='initiated')
    created_at=models.DateTimeField(auto_now_add=True)

                                              
                                              
                                              
                                              
                                              
                                             