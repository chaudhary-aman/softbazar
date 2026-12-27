from rest_framework.generics import ListCreateAPIView, RetrieveUpdateDestroyAPIView
from rest_framework.permissions import IsAuthenticatedOrReadOnly
from .models import product, category, ProductImage
from .serializers import CategorySerializer, ProductSerializer, ProductImageSerializer
from .permissions import IsSellerOrReadOnly
from rest_framework.exceptions import PermissionDenied
from rest_framework.generics import DestroyAPIView, CreateAPIView
from django.db.models import Q
from .pagination import ProductPagination
from django.core.cache import cache
from rest_framework.response import Response
import hashlib

def invalidate_product_list_cache():
    cache.add("products:list:version", 1, timeout=None)
    cache.incr("products:list:version")

def invalidate_category_list_cache():
    cache.add("categories:list:version", 1, timeout=None)
    cache.incr("categories:list:version")
class Category(ListCreateAPIView):
    queryset=category.objects.all()
    serializer_class=CategorySerializer
    permission_classes=[IsAuthenticatedOrReadOnly]

    def list(self, request, *args, **kwargs):
        version = cache.get("categories:list:version", 1)
        cache_key = f"categories:list:v{version}"

        cached_data = cache.get(cache_key)

        if cached_data is not None:
            print("Category list cache hit")
            return Response(cached_data)

        print("Category list cache miss")

        response = super().list(request, *args, **kwargs)

        if response.status_code == 200:
            cache.set(cache_key, response.data, timeout=300)

        return response
    def perform_create(self, serializer):
        serializer.save()
        invalidate_category_list_cache()

class CategoryDetailView(RetrieveUpdateDestroyAPIView):
    queryset=category.objects.all()
    serializer_class=CategorySerializer
    permission_classes=[IsAuthenticatedOrReadOnly]

    def perform_update(self, serializer):
        serializer.save()
        invalidate_category_list_cache()

    def perform_destroy(self, instance):
        instance.delete()
        invalidate_category_list_cache()

class ProductListCreateView(ListCreateAPIView):
    
    serializer_class=ProductSerializer
    permission_classes=[IsSellerOrReadOnly]
    pagination_class=ProductPagination
    def get_queryset(self):
            products=product.objects.select_related('category','seller').prefetch_related('images')
            category_id=self.request.query_params.get('category')
            search=self.request.query_params.get('search')
            if category_id:
                products=products.filter(category_id=category_id)
            if search:
                products= products.filter(
                    Q(name__icontains=search)
                    | Q(description__icontains=search)
                    |Q(category__name__icontains=search)
                    )
            sort=self.request.query_params.get('sort')
            if sort=='price_low':
                products=products.order_by('price')
            elif sort=='price_high':
                products=products.order_by('-price')
            elif sort=='newest':
                products=products.order_by('-created_at')
            elif sort=='oldest':
                products=products.order_by('created_at')

    
            return products
    
    def list(self, request, *args, **kwargs):
        query = request.get_full_path()
        query_hash = hashlib.sha256(query.encode()).hexdigest()
        version = cache.get("products:list:version", 1)
        cache_key = f"products:list:v{version}:{query_hash}"

        cached_data = cache.get(cache_key)

        if cached_data is not None:
            print("Product list cache hit")
            return Response(cached_data)

        print("Product list cache miss")

        response = super().list(request, *args, **kwargs)

        if response.status_code == 200:
            cache.set(cache_key, response.data, timeout=60)

        return response
    
    def perform_create(self, serializer):
        serializer.save(seller=self.request.user)
        invalidate_product_list_cache()

class ProductDetailView(RetrieveUpdateDestroyAPIView):
    queryset = product.objects.select_related('category','seller').prefetch_related('images')
    serializer_class = ProductSerializer
    permission_classes = [IsSellerOrReadOnly]

    def retrieve(self, request, *args, **kwargs):
        product_id=kwargs["pk"]
        cache_key=f"product:{product_id}"
        cached_product=cache.get(cache_key)

        if cached_product is not None:
            print("Cache hit")
            return Response(cached_product)

        print("cache miss")

        instance=self.get_object()
        serializer=self.get_serializer(instance)

        cache.set(cache_key,serializer.data,timeout=300)

        return Response(serializer.data)

    def perform_update(self, serializer):
        instance = serializer.save()
        cache.delete(f"product:{instance.pk}")
        invalidate_product_list_cache()

    def perform_destroy(self, instance):
        cache.delete(f"product:{instance.pk}")
        instance.delete()
        invalidate_product_list_cache()

        

class ProductImageUploadView(CreateAPIView):
    serializer_class = ProductImageSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]

    def perform_create(self, serializer):
        product = serializer.validated_data['product']

        if product.seller != self.request.user:
            raise PermissionDenied("access denied: you are not the seller of this product")

        serializer.save()
        cache.delete(f"product:{product.pk}")
        invalidate_product_list_cache()

class ProductImageDeleteView(DestroyAPIView):
    serializer_class=ProductImageSerializer
    permission_classes=[IsAuthenticatedOrReadOnly]
    def get_queryset(self):
        return ProductImage.objects.filter(
            product__seller=self.request.user
        )
    def perform_destroy(self, instance):
        product_id = instance.product_id
        instance.image.delete(save=False)
        instance.delete()
        cache.delete(f"product:{product_id}")
        invalidate_product_list_cache()