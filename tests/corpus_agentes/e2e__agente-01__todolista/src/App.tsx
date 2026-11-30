import { useState } from "react";
import {
  agregarTarea,
  alternarTarea,
  eliminarTarea,
  filtrarTareas,
  contarPendientes,
  type Filtro,
  type Tarea,
} from "./tareas";

export function App() {
  const [tareas, setTareas] = useState<Tarea[]>([]);
  const [texto, setTexto] = useState("");
  const [filtro, setFiltro] = useState<Filtro>("todas");

  const visibles = filtrarTareas(tareas, filtro);

  return (
    <main className="mx-auto max-w-md p-6">
      <h1 className="text-2xl font-bold mb-4">TodoLista</h1>

      <form
        className="flex gap-2 mb-4"
        onSubmit={(e) => {
          e.preventDefault();
          setTareas((prev) => agregarTarea(prev, texto));
          setTexto("");
        }}
      >
        <input
          className="flex-1 border rounded px-3 py-2"
          value={texto}
          onChange={(e) => setTexto(e.target.value)}
          placeholder="Nueva tarea"
        />
        <button className="bg-indigo-600 text-white rounded px-4 py-2" type="submit">
          Añadir
        </button>
      </form>

      <div className="flex gap-2 mb-4">
        {(["todas", "pendientes", "hechas"] as Filtro[]).map((f) => (
          <button
            key={f}
            onClick={() => setFiltro(f)}
            className={filtro === f ? "font-bold underline" : ""}
          >
            {f}
          </button>
        ))}
      </div>

      <ul className="space-y-2">
        {visibles.map((t) => (
          <li key={t.id} className="flex items-center gap-2">
            <input
              type="checkbox"
              checked={t.hecha}
              onChange={() => setTareas((prev) => alternarTarea(prev, t.id))}
            />
            <span className={t.hecha ? "line-through" : ""}>{t.texto}</span>
            <button className="ml-auto text-red-600" onClick={() => setTareas((prev) => eliminarTarea(prev, t.id))}>
              borrar
            </button>
          </li>
        ))}
      </ul>

      <p className="mt-4 text-sm">Pendientes: {contarPendientes(tareas)}</p>
    </main>
  );
}
