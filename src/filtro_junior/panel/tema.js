/* Aplica el tema guardado antes de pintar la página, para que no parpadee. La política de seguridad no admite scripts dentro de la página. */
(function () {
  try {
    var t = localStorage.getItem("fj-tema");
    if (t === "claro" || t === "oscuro") document.documentElement.setAttribute("data-tema", t);
  } catch (e) { /* sin almacenamiento: se queda en automático */ }
})();
