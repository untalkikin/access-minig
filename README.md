# Access Mining

Capacitación de seguridad en línea y control de acceso para personal externo de una mina
(proveedores, técnicos y visitas). El proveedor registra a su gente, cada persona ve el video
de seguridad y aprueba un examen, y recibe por correo un **QR** que el guardia escanea en caseta.

Una instalación = una mina. Los datos de la mina (nombre, logo, remitente) se editan en
*Admin → Configuración de la mina*.

## Flujo

```
Empresa se registra ──► Mina aprueba (admin) ──► Responsable da de alta personal
   (pendiente)            (correo al responsable)      (CURP validada, correo de activación)
                                                                │
Caseta escanea QR ◄── Correo con QR ◄── Aprueba examen ◄── Ve el video completo
 (entrada/salida,                         (opción múltiple,     (el servidor valida
  bitácora, quién                          calificado en         el avance real)
  está dentro)                             el servidor)
```

## Arquitectura

```
access_mining/
├── access_mining/   settings (todo sensible viene de .env), urls raíz
├── bases/           ClaseModelo (auditoría), mixins de rol, correo, ConfiguracionMina
├── cuentas/         Usuario (login por correo, roles), activación, JWT
├── proveedores/     EmpresaProveedora, Persona, validación de CURP
├── capacitacion/    Curso, Pregunta/Opción, Inscripción, Intento, Certificación, QR
├── acceso/          Bitácora de caseta, validación de QR, personas dentro
├── api/             Rutas /api/v1/, permisos, manejo de errores, throttling
└── templates/ static/
```

Cada app de dominio separa sus capas:

| Archivo | Qué contiene |
|---|---|
| `models.py` | Datos |
| `services.py` | **Reglas de negocio** (la única fuente de verdad) |
| `serializers.py` + `api_views.py` | API REST (DRF), para web y móvil |
| `forms.py` + `views.py` | Páginas web (templates Django) |

Las vistas web y la API llaman a los mismos servicios, así que la futura app en
React Native va a hacer exactamente lo mismo que la web.

**Autenticación:** la app móvil usa JWT (access de 15 min y refresh de 7 días con
rotación y lista negra). Las páginas web usan la sesión de Django con CSRF, así el
navegador nunca guarda tokens en JavaScript.

**Roles:** `ADMIN` (personal de la mina, usa el admin de Django), `RESPONSABLE`
(empresa proveedora), `TRABAJADOR`, `GUARDIA`. Un responsable también puede
registrarse como persona para capacitarse.

### Decisiones de seguridad

- **CURP sin RENAPO** (`proveedores/curp.py`): se verifica el formato oficial, el dígito
  verificador y que las posiciones de la CURP coincidan con el nombre, la fecha, el sexo y
  la entidad de nacimiento (incluye las reglas de MARÍA/JOSÉ, partículas, Ñ y palabras
  altisonantes). Detecta errores de captura y CURPs ajenas o inventadas. **No** prueba
  que la persona exista: para eso el guardia coteja una identificación oficial en caseta.
- **El video no se puede saltar**: el servidor acredita como máximo el tiempo real
  transcurrido entre latidos (cada 10 s, con un tope de 30 s). Adelantar el video, o dejarlo
  en pausa y saltar al final, no cuenta.
- **Examen**: las preguntas y el orden de las opciones se fijan al iniciar el intento. La
  respuesta correcta nunca llega al cliente y la calificación se hace en el servidor. Si se
  agotan los intentos, hay que volver a ver el video.
- **QR firmado (HMAC)**: no contiene datos personales y no se puede falsificar sin la
  `SECRET_KEY`. Generar uno nuevo invalida el anterior. La validación revisa vigencia,
  revocación, la baja de la persona y la suspensión de la empresa.
- **Bitácora inmutable**: también se registran los accesos denegados. La salida siempre se
  permite, para que nadie se quede adentro.
- **Baja lógica** (`activo`) y auditoría de quién creó o modificó cada registro: la
  información de capacitaciones es evidencia ante una auditoría (STPS).

## Instalación (desarrollo)

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows  (Linux/Mac: source .venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env          # y pon un SECRET_KEY nuevo
cd access_mining
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

En desarrollo los correos se imprimen en la consola. Con el servidor corriendo:

- Web: http://localhost:8000
- Admin: http://localhost:8000/admin/
- Documentación de la API (Swagger): http://localhost:8000/api/docs/

Pruebas: `python manage.py test` (desde `access_mining/`).

### Primeros pasos en el admin

1. *Configuración de la mina*: nombre, logo, correo de contacto (ahí llegan los avisos de
   empresas nuevas).
2. *Cursos*: sube el video (MP4 H.264), indica su duración en segundos, la calificación
   mínima, la vigencia y el número de intentos. Agrega las preguntas y, en cada una,
   sus opciones con exactamente una correcta.
3. *Usuarios*: crea los guardias con rol `GUARDIA`.
4. *Empresas proveedoras*: aprueba, rechaza o suspende las empresas con las acciones
   del listado.

## API v1 (resumen)

| Método | Ruta | Quién |
|---|---|---|
| POST | `/api/v1/auth/token/` · `token/refresh/` · `logout/` | todos |
| GET | `/api/v1/auth/yo/` | autenticado |
| POST | `/api/v1/proveedores/registro/` | público |
| GET/POST/PATCH/DELETE | `/api/v1/proveedores/trabajadores/` · `{id}/asignar-curso/` | responsable |
| POST | `/api/v1/proveedores/validar-curp/` | responsable |
| GET | `/api/v1/capacitacion/cursos/` | persona |
| GET/POST | `/api/v1/capacitacion/inscripciones/` · `{id}/avance/` · `{id}/examen/` · `{id}/renovar/` | persona |
| GET/POST | `/api/v1/capacitacion/certificaciones/` · `{id}/qr.png/` · `{id}/reenviar/` | persona |
| POST | `/api/v1/acceso/escanear/` | guardia |
| GET | `/api/v1/acceso/bitacora/` · `/api/v1/acceso/dentro/` | guardia |

Los errores de negocio siempre tienen esta forma:
`{"detail": "...", "codigo": "curp_invalida", "errores": {"campo": "mensaje"}}`.

## Producción (checklist)

- `.env` con `DEBUG=False`, una `SECRET_KEY` propia, `ALLOWED_HOSTS`,
  `CSRF_TRUSTED_ORIGINS`, `SITE_URL` con https, `DATABASE_URL` de PostgreSQL y SMTP real.
- `python manage.py collectstatic` y `python manage.py check --deploy`.
- **HTTPS obligatorio**: sin HTTPS el navegador no deja usar la cámara para escanear en caseta.
- Los videos pesan: sírvelos con nginx (o S3 o Cloudflare R2) y no con Django. Ajusta
  `client_max_body_size` para poder subirlos.
- Gunicorn + nginx detrás de un proxy (`SECURE_PROXY_SSL_HEADER` ya está configurado).
