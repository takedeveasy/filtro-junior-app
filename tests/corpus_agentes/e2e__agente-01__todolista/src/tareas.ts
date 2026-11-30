export type Tarea = {
  id: number;
  texto: string;
  hecha: boolean;
};

export type Filtro = "todas" | "pendientes" | "hechas";

export function agregarTarea(tareas: Tarea[], texto: string): Tarea[] {
  const limpio = texto.trim();
  if (limpio === "") return tareas;
  const id = tareas.reduce((max, t) => Math.max(max, t.id), 0) + 1;
  return [...tareas, { id, texto: limpio, hecha: false }];
}

export function alternarTarea(tareas: Tarea[], id: number): Tarea[] {
  return tareas.map((t) => (t.id === id ? { ...t, hecha: !t.hecha } : t));
}

export function eliminarTarea(tareas: Tarea[], id: number): Tarea[] {
  return tareas.filter((t) => t.id !== id);
}

export function filtrarTareas(tareas: Tarea[], filtro: Filtro): Tarea[] {
  if (filtro === "pendientes") return tareas.filter((t) => !t.hecha);
  if (filtro === "hechas") return tareas.filter((t) => t.hecha);
  return tareas;
}

export function contarPendientes(tareas: Tarea[]): number {
  return tareas.filter((t) => !t.hecha).length;
}
