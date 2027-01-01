
from django.db import models
from django.conf import settings
from django.contrib.postgres.indexes import GinIndex


class category(models.Model):
    name = models.CharField(max_length=100)
    slug = models.SlugField(max_length=100, blank=True, default='')
    description = models.TextField(max_length=500, blank=True, default='')

    class Meta:
        indexes = [
            GinIndex(
                fields=['name'],
                opclasses=['gin_trgm_ops'],
                name='category_name_trgm_idx',
            ),
        ]

    def __str__(self):
        return self.name


class product(models.Model):
    name = models.CharField(max_length=100)
    slug = models.SlugField(max_length=100, unique=True)
    description = models.TextField(max_length=500, blank=True)
    price = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    stock = models.PositiveIntegerField(default=0)

    category = models.ForeignKey(
        category,
        on_delete=models.PROTECT,
    )

    seller = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            GinIndex(
                fields=['name'],
                opclasses=['gin_trgm_ops'],
                name='product_name_trgm_idx',
            ),
            GinIndex(
                fields=['description'],
                opclasses=['gin_trgm_ops'],
                name='product_desc_trgm_idx',
            ),
            models.Index(
                fields=['price'],
                name='product_price_idx',
            ),
            models.Index(
                fields=['created_at'],
                name='product_created_idx',
            ),
            models.Index(
                fields=['category', 'price'],
                name='product_cat_price_idx',
            ),
            models.Index(
                fields=['category', 'created_at'],
                name='product_cat_created_idx',
            ),
        ]

        constraints = [
            models.CheckConstraint(
                condition=models.Q(price__gte=0),
                name='product_price_nonnegative',
            ),
        ]

    def __str__(self):
        return self.name


class ProductImage(models.Model):
    product = models.ForeignKey(
        product,
        on_delete=models.CASCADE,
        related_name='images',
    )

    image = models.ImageField(upload_to='product_images/')

    def __str__(self):
        return self.product.name
