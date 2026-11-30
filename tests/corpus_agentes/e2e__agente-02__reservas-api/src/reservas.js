// Reglas de negocio de las reservas: validar datos antes de guardar.
function validarReserva({ nombre, fecha, personas }) {
  const errores = [];
  if (!nombre || typeof nombre !== "string" || nombre.trim().length < 2) errores.push("nombre");
  if (!fecha || Number.isNaN(Date.parse(fecha))) errores.push("fecha");
  if (!Number.isInteger(personas) || personas < 1 || personas > 12) errores.push("personas");
  return { ok: errores.length === 0, errores };
}

module.exports = { validarReserva };
