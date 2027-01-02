from drf_spectacular.utils import extend_schema, extend_schema_view
from config.api_schema import MessageSerializer, ProfileSerializer, LoginResponseSerializer
from django.shortcuts import render
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .serializers import RegisterSerializer
from rest_framework.throttling import AnonRateThrottle
from .serializers import loginSerializer
from .serializers import AccountUpdateSerializer
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework.permissions import IsAuthenticated
@extend_schema_view(post=extend_schema(request=RegisterSerializer, responses={201: MessageSerializer}))
class RegisterView(APIView):
   # throttle_classes=[AnonRateThrottle]

    def post(self,request):
        serializer=RegisterSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({"message":"Account created successfully"},status=status.HTTP_201_CREATED)
        return Response(serializer.errors,status=status.HTTP_400_BAD_REQUEST)
@extend_schema_view(post=extend_schema(request=loginSerializer, responses=LoginResponseSerializer))
class loginView(APIView):
    def post(self,request):
        serializer=loginSerializer(data=request.data,context={'request':request})
        if serializer.is_valid():
            user=serializer.validated_data['user']
            refresh=RefreshToken.for_user(user)
            access=refresh.access_token
            return Response({
                "message":"Login successful",
                "refresh":str(refresh),
                "access":str(access),    
                },status=status.HTTP_200_OK)
        return Response(serializer.errors,status=status.HTTP_400_BAD_REQUEST)

@extend_schema_view(get=extend_schema(responses=ProfileSerializer), put=extend_schema(request=AccountUpdateSerializer, responses=MessageSerializer), patch=extend_schema(request=AccountUpdateSerializer, responses=MessageSerializer))
class profiles(APIView):
    permission_classes=[IsAuthenticated]

    def get(self,request):
        user=request.user
        return Response(
            {
                "id": user.id,
                "email": user.email,
                "first_name": user.first_name,
                "last_name": user.last_name,
                "role": user.role,
            },
            status=status.HTTP_200_OK)
    def put(self,request):
        return self.update_profile(request,partial=False)
    def patch(self,request):
        return self.update_profile(request,partial=True )

    def update_profile(self,request,partial):
        user=request.user
        serializer=AccountUpdateSerializer(user,data=request.data,partial=partial)
        if serializer.is_valid():
            serializer.save()
            return Response({"message":"Profile updated successfully"},status=status.HTTP_200_OK)
        return Response(serializer.errors,status=status.HTTP_400_BAD_REQUEST)
    