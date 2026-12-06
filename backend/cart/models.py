from django.db import models
from django.conf import settings
from products.models import product


class CartUser(models.Model):
    user=models.OneToOneField(settings.AUTH_USER_MODEL,on_delete=models.CASCADE,related_name='cart_user')
    created_at=models.DateTimeField(auto_now_add=True)
    updated_at=models.DateTimeField(auto_now=True)

class CartItem(models.Model):
    cart=models.ForeignKey(CartUser,on_delete=models.CASCADE,related_name='cart_items')
    product=models.ForeignKey(product,on_delete=models.CASCADE,related_name='cart_product')
    quantity=models.PositiveIntegerField(default=1)
    class Meta:
        constraints=[
            models.UniqueConstraint(fields=['cart', 'product'], name='unique_cart_product')
        ]
    
    def __str__(self):
        return f"{self.product.name} - {self.quantity}"

