from rest_framework import serializers
from .models import User
import re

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