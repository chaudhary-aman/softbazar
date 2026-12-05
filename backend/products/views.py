from rest_framework.generics import ListCreateAPIView, RetrieveUpdateDestroyAPIView
from rest_framework.permissions import IsAuthenticatedOrReadOnly
from .models import product, category, ProductImage
from .serializers import CategorySerializer, ProductSerializer, ProductImageSerializer
from .permissions import IsSellerOrReadOnly
from rest_framework.exceptions import PermissionDenied
from rest_framework.generics import DestroyAPIView, CreateAPIView
from django.db.models import Q
from .pagination import ProductPagination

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
            products=product.objects.all()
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
    queryset = product.objects.all()
    serializer_class = ProductSerializer
    permission_classes = [IsSellerOrReadOnly]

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
