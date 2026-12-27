// Cliente minimo de la API para las paginas web.
// Usa la sesion de Django (cookie HttpOnly) + token CSRF: el navegador
// nunca maneja JWT. La app movil usa la misma API con JWT.
(function () {
  function cookie(nombre) {
    const m = document.cookie.match(new RegExp("(^|;\\s*)" + nombre + "=([^;]*)"));
    return m ? decodeURIComponent(m[2]) : null;
  }

  async function peticion(metodo, url, datos) {
    const opciones = {
      method: metodo,
      credentials: "same-origin",
      headers: { "Accept": "application/json", "X-CSRFToken": cookie("csrftoken") },
    };
    if (datos !== undefined) {
      opciones.headers["Content-Type"] = "application/json";
      opciones.body = JSON.stringify(datos);
    }
    const r = await fetch(url, opciones);
    const cuerpo = r.status === 204 ? null : await r.json().catch(() => null);
    if (!r.ok) {
      const error = new Error((cuerpo && cuerpo.detail) || ("Error " + r.status));
      error.status = r.status;
      error.cuerpo = cuerpo;
      throw error;
    }
    return cuerpo;
  }

  window.api = {
    get: (url) => peticion("GET", url),
    post: (url, datos) => peticion("POST", url, datos || {}),
  };
})();
