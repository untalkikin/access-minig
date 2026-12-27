from rest_framework.throttling import AnonRateThrottle, UserRateThrottle


class LoginThrottle(AnonRateThrottle):
    scope = "login"


class RegistroThrottle(AnonRateThrottle):
    scope = "registro"


class CasetaThrottle(UserRateThrottle):
    scope = "caseta"
