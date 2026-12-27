from .models import ConfiguracionMina


def mina(request):
    return {"mina": ConfiguracionMina.actual()}
