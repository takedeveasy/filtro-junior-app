import { describe, it, expect } from "vitest";
import {
  agregarTarea,
  alternarTarea,
  eliminarTarea,
  filtrarTareas,
  contarPendientes,
  type Tarea,
} from "./tareas";

const base: Tarea[] = [
  { id: 1, texto: "Comprar pan", hecha: false },
  { id: 2, texto: "Estudiar React", hecha: true },
];

describe("agregarTarea", () => {
  it("añade una tarea nueva al final", () => {
    const res = agregarTarea(base, "Hacer tests");
    expect(res).toHaveLength(3);
    expect(res[2]).toEqual({ id: 3, texto: "Hacer tests", hecha: false });
  });

  it("recorta los espacios del texto", () => {
    const res = agregarTarea([], "   Llamar a mamá  ");
    expect(res[0].texto).toBe("Llamar a mamá");
  });

  it("no añade tareas vacías", () => {
    expect(agregarTarea(base, "   ")).toBe(base);
  });

  it("no modifica el array original", () => {
    agregarTarea(base, "Otra");
    expect(base).toHaveLength(2);
  });
});

describe("alternarTarea", () => {
  it("marca como hecha una tarea pendiente", () => {
    const res = alternarTarea(base, 1);
    expect(res[0].hecha).toBe(true);
  });

  it("desmarca una tarea hecha", () => {
    const res = alternarTarea(base, 2);
    expect(res[1].hecha).toBe(false);
  });

  it("no toca las demás tareas", () => {
    const res = alternarTarea(base, 1);
    expect(res[1]).toEqual(base[1]);
  });
});

describe("eliminarTarea", () => {
  it("quita la tarea con ese id", () => {
    const res = eliminarTarea(base, 1);
    expect(res.map((t) => t.id)).toEqual([2]);
  });
});

describe("filtrarTareas", () => {
  it("devuelve todas si el filtro es todas", () => {
    expect(filtrarTareas(base, "todas")).toHaveLength(2);
  });

  it("devuelve solo las pendientes", () => {
    expect(filtrarTareas(base, "pendientes").map((t) => t.id)).toEqual([1]);
  });

  it("devuelve solo las hechas", () => {
    expect(filtrarTareas(base, "hechas").map((t) => t.id)).toEqual([2]);
  });
});

describe("contarPendientes", () => {
  it("cuenta las tareas sin hacer", () => {
    expect(contarPendientes(base)).toBe(1);
  });
});
