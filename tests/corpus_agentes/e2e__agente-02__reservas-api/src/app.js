const express = require("express");
const { validarReserva } = require("./reservas");

function crearApp() {
  const app = express();
  app.use(express.json());
  app.get("/salud", (req, res) => res.json({ ok: true }));
  app.post("/reservas", (req, res) => {
    const r = validarReserva(req.body || {});
    if (!r.ok) return res.status(400).json({ error: "Datos no válidos", campos: r.errores });
    return res.status(201).json({ mensaje: "Reserva creada" });
  });
  return app;
}

module.exports = { crearApp };
