from rest_framework import serializers
from .models import User
import re
from django.contrib.auth import authenticate

class RegisterSerializer(serializers.ModelSerializer):
    class Meta:
        model=User
        fields=['email','password']
        extra_kwargs={'password':{'write_only':True}}

    def validate_email(self,value):
        if(User.objects.filter(email=value).exists()):
            raise serializers.ValidationError("Email already exists")
        return value

    def validate_password(self,value):
        if len(value) < 8:
            raise serializers.ValidationError("password must be at least 8 characters")
        if not re.search(r'[A-Z]', value):
            raise serializers.ValidationError("password must contain at least one uppercase letter")
        if not re.search(r'[a-z]', value):
            raise serializers.ValidationError("password must contain at least one lowercase letter")
        if not re.search(r'[0-9]', value):
            raise serializers.ValidationError("password must contain at least one digit")
        if not re.search(r'[!@#$%^&*(),.?":{}|<>]', value):
            raise serializers.ValidationError("password must contain at least one special character")
        return value

    def create(self,validated_data):
        return User.objects.create_user(**validated_data)

class loginSerializer(serializers.Serializer):
    email=serializers.EmailField()
    password=serializers.CharField(write_only=True)

    def validate(self,data):
        email=data.get('email')
        password=data.get('password')
        user=authenticate(email=email,password=password)
        if user is None:
            raise serializers.ValidationError("Invalid email or password")
        data['user']=user
        return data
        




class AccountUpdateSerializer(serializers.ModelSerializer):

    def validate_first_name(self, value):
        value = value.strip()

        if not value:
            raise serializers.ValidationError(
                "First name cannot be empty"
            )

        if not value.replace(" ", "").isalpha():
            raise serializers.ValidationError(
                "First name must contain only letters"
            )

        return value

    def validate_last_name(self, value):
        value = value.strip()

        if not value:
            raise serializers.ValidationError(
                "Last name cannot be empty"
            )

        if not value.replace(" ", "").isalpha():
            raise serializers.ValidationError(
                "Last name must contain only letters"
            )

        return value

    class Meta:
        model = User
        fields = ['first_name', 'last_name']