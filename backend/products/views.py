
import hashlib

from django.core.cache import cache
from django.db.models import Q

from rest_framework.exceptions import PermissionDenied
from rest_framework.generics import (
    ListCreateAPIView,
    RetrieveUpdateDestroyAPIView,
    CreateAPIView,
    DestroyAPIView,
)
from rest_framework.permissions import IsAuthenticatedOrReadOnly
from rest_framework.response import Response

from .models import product, category, ProductImage
from .serializers import (
    CategorySerializer,
    ProductSerializer,
    ProductImageSerializer,
)
from .permissions import IsSellerOrReadOnly
from .pagination import ProductPagination


# -------------------------
# Cache invalidation helpers
# -------------------------

def increment_cache_version(key):
    cache.add(key, 1, timeout=None)
    cache.incr(key)


def invalidate_product_list_cache():
    increment_cache_version("products:list:version")


def invalidate_category_list_cache():
    increment_cache_version("categories:list:version")


# -------------------------
# Category views
# -------------------------

class Category(ListCreateAPIView):
    queryset = category.objects.all()
    serializer_class = CategorySerializer
    permission_classes = [IsAuthenticatedOrReadOnly]

    def list(self, request, *args, **kwargs):
        version = cache.get("categories:list:version", 1)
        cache_key = f"categories:list:v{version}"

        cached_data = cache.get(cache_key)

        if cached_data is not None:
            return Response(cached_data)

        response = super().list(request, *args, **kwargs)

        if response.status_code == 200:
            cache.set(cache_key, response.data, timeout=300)

        return response

    def perform_create(self, serializer):
        serializer.save()
        invalidate_category_list_cache()
        invalidate_product_list_cache()


class CategoryDetailView(RetrieveUpdateDestroyAPIView):
    queryset = category.objects.all()
    serializer_class = CategorySerializer
    permission_classes = [IsAuthenticatedOrReadOnly]

    def perform_update(self, serializer):
        serializer.save()
        invalidate_category_list_cache()
        invalidate_product_list_cache()

    def perform_destroy(self, instance):
        instance.delete()
        invalidate_category_list_cache()
        invalidate_product_list_cache()


# -------------------------
# Product list and create
# -------------------------

class ProductListCreateView(ListCreateAPIView):
    serializer_class = ProductSerializer
    permission_classes = [IsSellerOrReadOnly]
    pagination_class = ProductPagination

    def get_queryset(self):
        products = (
            product.objects
            .select_related("category", "seller")
            .prefetch_related("images")
        )

        category_id = self.request.query_params.get("category")
        search = self.request.query_params.get("search")
        sort = self.request.query_params.get("sort")

        if category_id:
            products = products.filter(category_id=category_id)

        if search:
            products = products.filter(
                Q(name__icontains=search)
                | Q(description__icontains=search)
                | Q(category__name__icontains=search)
            )

        sort_options = {
            "price_low": "price",
            "price_high": "-price",
            "newest": "-created_at",
            "oldest": "created_at",
        }

        if sort in sort_options:
            products = products.order_by(sort_options[sort], "pk")
        else:
            products = products.order_by("pk")

        return products

    def list(self, request, *args, **kwargs):
        query = request.get_full_path()
        query_hash = hashlib.sha256(query.encode()).hexdigest()

        version = cache.get("products:list:version", 1)
        cache_key = f"products:list:v{version}:{query_hash}"

        cached_data = cache.get(cache_key)

        if cached_data is not None:
            return Response(cached_data)

        response = super().list(request, *args, **kwargs)

        if response.status_code == 200:
            cache.set(cache_key, response.data, timeout=60)

        return response

    def perform_create(self, serializer):
        serializer.save(seller=self.request.user)
        invalidate_product_list_cache()


# -------------------------
# Product detail
# -------------------------

class ProductDetailView(RetrieveUpdateDestroyAPIView):
    queryset = (
        product.objects
        .select_related("category", "seller")
        .prefetch_related("images")
    )

    serializer_class = ProductSerializer
    permission_classes = [IsSellerOrReadOnly]

    def retrieve(self, request, *args, **kwargs):
        product_id = kwargs["pk"]

        category_version = cache.get("categories:list:version", 1)
        cache_key = f"product:{product_id}:category:v{category_version}"

        cached_product = cache.get(cache_key)

        if cached_product is not None:
            return Response(cached_product)

        instance = self.get_object()
        serializer = self.get_serializer(instance)

        cache.set(cache_key, serializer.data, timeout=300)

        return Response(serializer.data)

    def perform_update(self, serializer):
        instance = serializer.save()

        cache.delete_pattern(f"product:{instance.pk}:*")
        invalidate_product_list_cache()

    def perform_destroy(self, instance):
        product_id = instance.pk

        instance.delete()

        cache.delete_pattern(f"product:{product_id}:*")
        invalidate_product_list_cache()


# -------------------------
# Product image upload
# -------------------------

class ProductImageUploadView(CreateAPIView):
    serializer_class = ProductImageSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]

    def perform_create(self, serializer):
        product_instance = serializer.validated_data["product"]

        if product_instance.seller != self.request.user:
            raise PermissionDenied(
                "Access denied: you are not the seller of this product."
            )

        serializer.save()

        cache.delete_pattern(f"product:{product_instance.pk}:*")
        invalidate_product_list_cache()


# -------------------------
# Product image deletion
# -------------------------

class ProductImageDeleteView(DestroyAPIView):
    serializer_class = ProductImageSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]

    def get_queryset(self):
        return ProductImage.objects.filter(
            product__seller=self.request.user
        )

    def perform_destroy(self, instance):
        product_id = instance.product_id

        instance.image.delete(save=False)
        instance.delete()

        cache.delete_pattern(f"product:{product_id}:*")
        invalidate_product_list_cache()
