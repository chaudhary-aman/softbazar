from django.contrib import admin
from .models import category, product, ProductImage

@admin.register(category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("id","name", "slug")

@admin.register(product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("id","name", "slug", "category", "price", "stock")
    list_filter = ("category",)
    search_fields = ("name", "description")
    prepopulated_fields = {"slug": ("name",)}
    

@admin.register(ProductImage)
class ProductImageAdmin(admin.ModelAdmin):
    list_display = ("id", "product", "image")
    
