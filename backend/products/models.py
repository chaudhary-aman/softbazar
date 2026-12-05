from django.db import models
from django.contrib.auth.base_user import BaseUserManager
from django.conf import settings


class category(models.Model):
    name=models.CharField(max_length=100)
    slug=models.SlugField(max_length=100,blank=True,default='')
    description=models.TextField(max_length=500,blank=True,default='')
    

    def __str__(self):
        return self.name

class product(models.Model):
    name=models.CharField(max_length=100)
    slug=models.SlugField(max_length=100,unique=True)
    description=models.TextField(max_length=500,blank=True)
    price=models.DecimalField(max_digits=10,decimal_places=2,default=0.00)
    stock=models.PositiveIntegerField(default=0)

    category=models.ForeignKey(category,on_delete=models.PROTECT)
    seller = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    created_at=models.DateTimeField(auto_now_add=True)
    def __str__(self):
        return self.name

class ProductImage(models.Model):
    product=models.ForeignKey(product,on_delete=models.CASCADE,related_name='images')
    image=models.ImageField(upload_to='product_images/')

    def __str__(self):
        return self.product.name

