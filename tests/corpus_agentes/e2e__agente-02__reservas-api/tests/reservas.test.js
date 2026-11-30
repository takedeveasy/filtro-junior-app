const { validarReserva } = require("../src/reservas");

const base = { nombre: "Ana", fecha: "2026-11-02", personas: 2 };
const casosValidos = ["Ana", "Jo", "María López", "Luis", "Pau", "Eva", "Sam", "Nora", "Iván", "Ruth"];
const casosNombreMal = ["", "A", "   ", null, 42, undefined, "  X  ", "\t", "B", "C"];

describe("validarReserva", () => {
  test.each(casosValidos)("acepta el nombre %s", (nombre) => {
    expect(validarReserva({ ...base, nombre }).ok).toBe(true);
  });

  test.each(casosNombreMal)("rechaza el nombre %p", (nombre) => {
    expect(validarReserva({ ...base, nombre }).errores).toContain("nombre");
  });

  test.each([1, 2, 4, 6, 8, 10, 12])("acepta %i personas", (personas) => {
    expect(validarReserva({ ...base, personas }).ok).toBe(true);
  });

  test.each([0, -1, 13, 2.5, "2"])("rechaza %p personas", (personas) => {
    expect(validarReserva({ ...base, personas }).errores).toContain("personas");
  });

  test("rechaza una fecha vacía", () => {
    expect(validarReserva({ ...base, fecha: "" }).errores).toContain("fecha");
  });
});
