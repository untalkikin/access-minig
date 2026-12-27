from drf_spectacular.utils import extend_schema
from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView

from api.throttles import LoginThrottle

from .serializers import TokenSerializer, UsuarioSerializer


class LoginView(TokenObtainPairView):
    """POST {email, password} -> {access, refresh}."""

    serializer_class = TokenSerializer
    throttle_classes = [LoginThrottle]


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField()


class LogoutView(APIView):
    """Invalida el refresh token (cerrar sesion en la app movil)."""

    @extend_schema(request=LogoutSerializer, responses={205: None})
    def post(self, request):
        s = LogoutSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        try:
            RefreshToken(s.validated_data["refresh"]).blacklist()
        except TokenError:
            return Response({"detail": "Token invalido o ya expirado."}, status=status.HTTP_400_BAD_REQUEST)
        return Response(status=status.HTTP_205_RESET_CONTENT)


class YoView(APIView):
    @extend_schema(responses=UsuarioSerializer)
    def get(self, request):
        return Response(UsuarioSerializer(request.user).data)
