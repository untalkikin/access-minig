class ReglaNegocioError(Exception):
    """Se viola una regla del dominio (no es un error de programacion).

    La capa de servicios la lanza; la API la convierte en HTTP 400 y las
    vistas web la muestran en el formulario. `errores` es {campo: mensaje}.
    """

    def __init__(self, mensaje, errores=None, codigo="regla_negocio"):
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.errores = errores or {}
        self.codigo = codigo
