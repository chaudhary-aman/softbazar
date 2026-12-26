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

class Category(ListCreateAPIView):
    queryset=category.objects.all()
    serializer_class=CategorySerializer
    permission_classes=[IsAuthenticatedOrReadOnly]

class CategoryDetailView(RetrieveUpdateDestroyAPIView):
    queryset=category.objects.all()
    serializer_class=CategorySerializer
    permission_classes=[IsAuthenticatedOrReadOnly]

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

    def perform_create(self, serializer):
        serializer.save(seller=self.request.user)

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

    def perform_update(self,serializer):
        instance=serializer.save()
        cache.delete(f"product:{instance.pk}")

    def perform_destroy(self, instance):
        cache.delete(f"product:{instance.pk}")
        instance.delete()

        

class ProductImageUploadView(CreateAPIView):
    serializer_class = ProductImageSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]

    def perform_create(self,serializer):
       product=serializer.validated_data['product']
       if product.seller!=self.request.user:
           raise PermissionDenied("access denied: you are not the seller of this product")
       serializer.save()
class ProductImageDeleteView(DestroyAPIView):
    serializer_class=ProductImageSerializer
    permission_classes=[IsAuthenticatedOrReadOnly]
    def get_queryset(self):
        return ProductImage.objects.filter(
            product__seller=self.request.user
        )
    def perform_destroy(self,instance):
        instance.image.delete(save=False)
        instance.delete()
    