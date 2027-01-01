
from rest_framework import serializers

from .models import product, category, ProductImage


class CategorySerializer(serializers.ModelSerializer):

    class Meta:
        model = category
        fields = ["id", "name"]
        read_only_fields = ["id"]

    def validate_name(self, value):
        value = value.strip()

        if not value:
            raise serializers.ValidationError(
                "Category name cannot be empty."
            )

        return value


class ProductImageSerializer(serializers.ModelSerializer):

    class Meta:
        model = ProductImage
        fields = ["id", "product", "image"]
        read_only_fields = ["id"]


class ProductSerializer(serializers.ModelSerializer):

    images = ProductImageSerializer(many=True, read_only=True)

    category_name = serializers.CharField(
        source="category.name",
        read_only=True
    )

    class Meta:
        model = product
        fields = [
            "id",
            "name",
            "slug",
            "description",
            "stock",
            "price",
            "category",
            "created_at",
            "images",
            "category_name",
        ]

        read_only_fields = ["id", "created_at"]

    def validate_name(self, value):
        value = value.strip()

        if not value:
            raise serializers.ValidationError(
                "Product name cannot be empty."
            )

        return value

    def validate_description(self, value):
        value = value.strip()

        if not value:
            raise serializers.ValidationError(
                "Product description cannot be empty."
            )

        return value

    def validate_stock(self, value):
        if value < 0:
            raise serializers.ValidationError(
                "Stock cannot be negative."
            )

        return value

    def validate_price(self, value):
        if value < 0:
            raise serializers.ValidationError(
                "Price cannot be negative."
            )

        return value

    def validate_category(self, value):
        if not value:
            raise serializers.ValidationError(
                "Category cannot be empty."
            )

        return value
