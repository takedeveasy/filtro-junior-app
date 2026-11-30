/* Panel de Filtro Junior: sin frameworks ni recursos externos. Todo el texto de usuario se pone con textContent. */
(function () {
  "use strict";

  const TOKEN = (document.querySelector('meta[name="filtro-token"]') || {}).content || "";
  const PANTALLAS = ["inicio", "perfil", "cv", "ofertas", "proyectos", "linkedin", "github", "empresas", "candidaturas", "plantillas"];
  const LENGUAJES_GITHUB = ["java", "javascript", "typescript", "python", "kotlin", "php", "c#", "go", "rust", "ruby", "swift"];
  // Enlaces de fuera que el panel abre en otra pestaña (solo navegación: el panel no carga nada de ellos).
  const WEB = {
    linkedinDatos: "https://www.linkedin.com/mypreferences/d/download-my-data",
    linkedinPerfil: "https://www.linkedin.com/in/me/",
    githubToken: "https://github.com/settings/personal-access-tokens",
    githubNuevo: "https://github.com/new",
  };
  let estado = null;
  let sesionInforme = 0;

  // ---------------------------------------------------------------- utilidades
  // «1 oferta», «3 ofertas»: el número con la forma que toca, en vez de «oferta(s)».
  const plural = (n, singular, varias) => n + " " + (n === 1 ? singular : varias);
  const normal = (s) => String(s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().trim();

  function el(etiqueta, atributos, ...hijos) {
    const nodo = document.createElement(etiqueta);
    for (const [clave, valor] of Object.entries(atributos || {})) {
      if (valor === false || valor === null || valor === undefined) continue;
      if (clave === "clase") nodo.className = valor;
      else if (clave.startsWith("on")) nodo.addEventListener(clave.slice(2), valor);
      else if (clave === "valor") nodo.value = valor;
      else nodo.setAttribute(clave, valor === true ? "" : valor);
    }
    for (const hijo of hijos.flat()) {
      if (hijo === null || hijo === undefined || hijo === false) continue;
      nodo.append(hijo.nodeType ? hijo : document.createTextNode(String(hijo)));
    }
    return nodo;
  }

  const $ = (id) => document.getElementById(id);
  const vaciar = (nodo) => { while (nodo.firstChild) nodo.removeChild(nodo.firstChild); return nodo; };
  const fuera = (href, texto, clase) => el("a", { href: /^https?:\/\//i.test(String(href || "")) ? href : null, target: "_blank", rel: "noopener noreferrer", clase: clase || null }, texto,
    el("span", { clase: "visualmente-oculto" }, " (se abre en otra pestaña)"));

  async function api(ruta, cuerpo, opciones) {
    const sep = ruta.includes("?") ? "&" : "?";
    const ajustes = { method: cuerpo === undefined && !(opciones && opciones.post) ? "GET" : "POST", headers: { "X-Filtro-Token": TOKEN } };
    if (opciones && opciones.crudo) {
      ajustes.body = opciones.crudo;
    } else if (cuerpo !== undefined) {
      ajustes.headers["Content-Type"] = "application/json";
      ajustes.body = JSON.stringify(cuerpo);
    }
    let respuesta;
    try {
      respuesta = await fetch(ruta + sep + "t=" + encodeURIComponent(TOKEN), ajustes);
    } catch (e) {
      throw new Error("He perdido la conexión con Filtro Junior. Comprueba que la ventana negra del programa sigue abierta.");
    }
    let datos = {};
    try { datos = await respuesta.json(); } catch (e) { /* sin cuerpo */ }
    if (!respuesta.ok) throw new Error(datos.error || "No he podido hacerlo. Vuelve a probar.");
    return datos;
  }

  // Pasa el foco a algo que no es un control (el aviso, el título de una pantalla): tabindex -1 lo hace enfocable sin meterlo en el orden del Tab.
  function enfocar(nodo) {
    if (!nodo) return;
    if (!nodo.hasAttribute("tabindex")) nodo.setAttribute("tabindex", "-1");
    nodo.focus({ preventScroll: true });
  }

  let numeroAviso = 0;
  // El último error que has visto, para «Copiar datos para la incidencia» (el servidor le quita rutas con tu usuario, correos y tokens).
  let ultimoError = "";
  // Los errores se quedan hasta que los cierras (o haces otra cosa); los «ok» se van solos, pero tarde y no mientras los lees o los tocas.
  function avisar(texto, tipo) {
    const caja = $("aviso-global");
    const mio = ++numeroAviso;
    const activo = document.activeElement;
    // Tras repintar la pantalla, el botón que has pulsado ya no existe y el foco habría vuelto al principio de la página.
    const sinFoco = !activo || activo === document.body || !activo.isConnected;
    vaciar(caja);
    if (!texto) { caja.className = "aviso oculto"; return; }
    if (tipo !== "ok") ultimoError = String(texto);
    caja.className = "aviso con-cierre " + (tipo || "error");
    caja.setAttribute("role", tipo === "ok" ? "status" : "alert");
    caja.append(el("span", { clase: "texto-aviso" }, texto),
      el("button", { type: "button", clase: "cerrar", "aria-label": "Cerrar el aviso", onclick: () => avisar("") }, "×"));
    if (tipo === "ok") {
      const intentar = () => {
        if (numeroAviso !== mio) return;
        if (caja.matches(":hover") || caja.contains(document.activeElement)) { setTimeout(intentar, 4000); return; }
        avisar("");
      };
      setTimeout(intentar, 12000);
    }
    caja.scrollIntoView({ block: "nearest" });
    if (tipo !== "ok" || sinFoco) enfocar(caja);
  }

  async function protegido(accion) {
    try { avisar(""); return await accion(); }
    catch (e) { avisar(e.message || String(e)); return null; }
  }

  function cajaProgreso(contenedor, titulo) {
    vaciar(contenedor);
    const detalle = el("p", { clase: "detalle" });
    contenedor.append(el("div", { clase: "progreso", role: "status", "aria-live": "polite" }, el("div", { clase: "rueda", "aria-hidden": "true" }),
      el("div", {}, el("p", {}, el("b", {}, titulo)), detalle)));
    // Las líneas «@@…» son para la página (el estado de cada proyecto), no para leerlas.
    return (mensajes) => { detalle.textContent = (mensajes || []).filter((m) => !m.startsWith("@@")).slice(-3).join("\n"); };
  }

  // Lanza una operación larga y pregunta cada segundo cómo va. Devuelve el resultado o lanza el error del módulo.
  async function correr(ruta, cuerpo, contenedor, titulo, alMensaje) {
    const pintar = cajaProgreso(contenedor, titulo);
    try {
      const { trabajo } = await api(ruta, cuerpo || {});
      for (;;) {
        await new Promise((r) => setTimeout(r, 1000));
        const t = await api("/api/trabajo?id=" + encodeURIComponent(trabajo));
        pintar(t.mensajes);
        if (alMensaje) alMensaje(t.mensajes || []);
        if (t.estado === "hecho") return t.resultado;
        if (t.estado === "error") throw new Error(t.error || "No se pudo terminar.");
      }
    } finally {
      vaciar(contenedor);
    }
  }

  function bloquear(boton, activo) {
    if (!boton) return;
    boton.disabled = activo;
    if (activo) boton.setAttribute("aria-busy", "true"); else boton.removeAttribute("aria-busy");
  }

  async function conBoton(boton, contenedor, titulo, ruta, cuerpo, alMensaje) {
    bloquear(boton, true);
    try { return await correr(ruta, cuerpo, contenedor, titulo, alMensaje); }
    finally { bloquear(boton, false); }
  }

  function informe(contenedor, clave) {
    vaciar(contenedor);
    if (!clave) return;
    const marco = el("iframe", { clase: "marco", title: "Informe: " + String(clave).replace(/-/g, " "), src: "/informe/" + encodeURIComponent(clave) + "?t=" + encodeURIComponent(TOKEN) + "&v=" + (++sesionInforme) });
    marco.ajustar = () => {
      try { marco.style.height = Math.max(240, marco.contentDocument.documentElement.offsetHeight + 8) + "px"; } catch (e) { marco.style.height = "700px"; }
    };
    marco.addEventListener("load", () => { temaDelMarco(marco); marco.ajustar(); setTimeout(marco.ajustar, 300); setTimeout(marco.ajustar, 1500); });
    contenedor.append(marco);
    contenedor.scrollIntoView({ block: "start", behavior: "smooth" });
  }

  // El informe es otro documento: no ve el tema que el usuario ha elegido en el panel, así que se le pasa el mismo (o ninguno, para seguir al sistema).
  function temaDelMarco(marco) {
    try {
      const raiz = marco.contentDocument.documentElement, tema = document.documentElement.getAttribute("data-tema");
      if (tema) raiz.setAttribute("data-tema", tema); else raiz.removeAttribute("data-tema");
    } catch (e) { /* un informe aún sin cargar */ }
  }

  // Un marco dentro de una pantalla oculta mide cero: se vuelve a medir al mostrarla y al cambiar el ancho de la ventana.
  function ajustarMarcos() {
    document.querySelectorAll(".pantalla.activa iframe.marco").forEach((m) => { if (m.ajustar) m.ajustar(); });
  }

  // La nota dentro de un anillo que se llena hasta ella (el CSS lee la variable --n; style.setProperty no choca con la CSP).
  function anilloNota(nota) {
    // Los mismos cortes que el anillo de los informes: 75 o más, bien; menos de 50, mal.
    const tramo = nota >= 75 ? " ok" : nota < 50 ? " mal" : "";
    const anillo = el("div", { clase: "anillo" + tramo }, el("div", { clase: "num" }, String(nota), el("small", {}, " de 100")));
    anillo.style.setProperty("--n", String(Math.max(0, Math.min(100, Number(nota) || 0))));
    return anillo;
  }

  function sinCandidatura(contenedor) {
    vaciar(contenedor);
    contenedor.append(el("div", { clase: "aviso" }, "Antes de empezar, cuéntame unas cosas en ", el("a", { href: "#inicio" }, "Inicio"), "."));
  }

  function zonaDeArrastre(boton, texto, alSoltar) {
    const zona = el("div", { clase: "zona" }, boton, el("p", {}, texto));
    for (const ev of ["dragenter", "dragover"]) zona.addEventListener(ev, (e) => { e.preventDefault(); zona.classList.add("sobre"); });
    for (const ev of ["dragleave", "drop"]) zona.addEventListener(ev, (e) => { e.preventDefault(); zona.classList.remove("sobre"); });
    zona.addEventListener("drop", (e) => alSoltar(e.dataTransfer.files[0]));
    return zona;
  }

  // Selector múltiple con autocompletado: escribe para filtrar, Enter o coma para añadir, Retroceso para quitar el último.
  // Con `nuevos`, también acepta lo que no está en la lista (una tecnología o una ciudad que no conozco).
  function multiselector(id, opciones, iniciales, cfg) {
    cfg = cfg || {};
    let valores = (iniciales || []).slice();
    let visibles = [];
    let activa = -1;
    const chips = el("span", { clase: "ms-chips" });
    const entrada = el("input", { type: "text", id, autocomplete: "off", role: "combobox", "aria-autocomplete": "list", "aria-expanded": "false",
      "aria-controls": id + "-lista", placeholder: cfg.placeholder || "Escribe para buscar…" });
    const lista = el("ul", { clase: "ms-lista oculto", id: id + "-lista", role: "listbox" });
    const caja = el("div", { clase: "ms" }, chips, entrada, lista);
    caja.addEventListener("click", (e) => { if (e.target === caja || e.target === chips) entrada.focus(); });
    const avisarCambio = () => caja.dispatchEvent(new Event("cambio"));

    function pintarChips() {
      vaciar(chips);
      for (const v of valores) {
        chips.append(el("span", { clase: "ms-chip" }, v,
          el("button", { type: "button", "aria-label": "Quitar " + v, onclick: (e) => { e.stopPropagation(); quitar(v); } }, "×")));
      }
    }
    function anadir(texto) {
      const v = String(texto || "").replace(/\s+/g, " ").trim().replace(/^,|,$/g, "");
      if (!v) return;
      const canon = opciones.find((o) => normal(o) === normal(v));
      if (!canon && !cfg.nuevos) { avisar("«" + v + "» no está en la lista. Elige una de las opciones."); return; }
      const final = canon || v;
      if (!valores.some((x) => normal(x) === normal(final))) valores.push(final);
      entrada.value = "";
      pintarChips(); filtrar(); avisarCambio();
    }
    function quitar(v) {
      valores = valores.filter((x) => x !== v);
      pintarChips(); filtrar(); avisarCambio(); entrada.focus();
    }
    function mostrarLista(si) {
      lista.classList.toggle("oculto", !si);
      entrada.setAttribute("aria-expanded", si ? "true" : "false");
    }
    function filtrar() {
      const q = normal(entrada.value);
      visibles = opciones.filter((o) => !valores.some((v) => normal(v) === normal(o)) && (!q || normal(o).includes(q)));
      visibles.sort((a, b) => (normal(a).startsWith(q) ? 0 : 1) - (normal(b).startsWith(q) ? 0 : 1));
      visibles = visibles.slice(0, 12);
      if (cfg.nuevos && q && !opciones.some((o) => normal(o) === q) && !valores.some((v) => normal(v) === q)) visibles.push({ nuevo: entrada.value.trim() });
      activa = -1;
      vaciar(lista);
      visibles.forEach((o, i) => {
        const texto = typeof o === "string" ? o : "Añadir «" + o.nuevo + "»";
        const li = el("li", { role: "option", id: id + "-op-" + i, clase: typeof o === "string" ? "" : "nuevo" }, texto);
        li.addEventListener("mousedown", (e) => e.preventDefault());
        li.addEventListener("click", () => anadir(typeof o === "string" ? o : o.nuevo));
        lista.append(li);
      });
      mostrarLista(document.activeElement === entrada && visibles.length > 0);
    }
    function marcar(i) {
      activa = i;
      [...lista.children].forEach((li, n) => li.setAttribute("aria-selected", n === i ? "true" : "false"));
      if (i >= 0) { entrada.setAttribute("aria-activedescendant", id + "-op-" + i); lista.children[i].scrollIntoView({ block: "nearest" }); }
      else entrada.removeAttribute("aria-activedescendant");
    }
    entrada.addEventListener("input", () => { if (entrada.value.includes(",")) { entrada.value.split(",").forEach(anadir); return; } filtrar(); });
    entrada.addEventListener("focus", filtrar);
    entrada.addEventListener("blur", () => setTimeout(() => mostrarLista(false), 120));
    entrada.addEventListener("keydown", (e) => {
      if (e.key === "ArrowDown") { e.preventDefault(); if (lista.classList.contains("oculto")) filtrar(); marcar(Math.min(visibles.length - 1, activa + 1)); }
      else if (e.key === "ArrowUp") { e.preventDefault(); marcar(Math.max(-1, activa - 1)); }
      else if (e.key === "Enter") {
        e.preventDefault();
        const o = activa >= 0 ? visibles[activa] : (visibles.find((x) => typeof x === "string" && normal(x) === normal(entrada.value)) || null);
        if (o) anadir(typeof o === "string" ? o : o.nuevo); else anadir(entrada.value);
      } else if (e.key === "Escape") mostrarLista(false);
      else if (e.key === "Backspace" && !entrada.value && valores.length) quitar(valores[valores.length - 1]);
    });
    pintarChips();
    return { nodo: caja, entrada, valores: () => valores.concat(entrada.value.trim() && cfg.nuevos ? [entrada.value.trim()] : []) };
  }

  // ---------------------------------------------------------------- navegación
  function pantallaActual() {
    const h = (location.hash || "#inicio").slice(1);
    return PANTALLAS.includes(h) ? h : "inicio";
  }

  let primeraPantalla = true;     // al abrir el panel no se roba el foco; al cambiar de pantalla, sí

  function mostrar() {
    const actual = pantallaActual();
    for (const p of PANTALLAS) {
      $("p-" + p).classList.toggle("activa", p === actual);
      const enlace = document.querySelector('.menu a[data-pantalla="' + p + '"]');
      if (enlace) { if (p === actual) enlace.setAttribute("aria-current", "page"); else enlace.removeAttribute("aria-current"); }
    }
    const movil = $("menu-movil");
    if (movil) movil.value = actual;
    const aviso = $("aviso-global");
    if (!aviso.classList.contains("error")) aviso.className = "aviso oculto";
    window.scrollTo(0, 0);
    ajustarMarcos();
    aplicarGlosario($("p-" + actual));
    if (!primeraPantalla) enfocar(document.querySelector("#p-" + actual + " h2"));
    primeraPantalla = false;
  }

  async function recargar() {
    estado = await api("/api/estado");
    // La búsqueda va aparte (es grande): se vuelve a pedir en cada recarga para que Ofertas y Empresas enseñen la última.
    busqueda = null;
    if (estado.hay_candidatura) { try { busqueda = await api("/api/busqueda"); } catch (e) { busqueda = null; } }
    pintarPie();
    pintarInicio();
    pintarPerfil();
    pintarCV();
    pintarOfertas();
    pintarProyectos();
    pintarLinkedIn();
    pintarGitHub();
    pintarEmpresas();
    pintarCandidaturas();
    pintarPlantillas();
  }

  function pintarPie() {
    const pie = vaciar($("pie"));
    pie.append(el("span", {}, "Filtro Junior v" + estado.version), el("span", {}, "takedeveasy · tus datos no salen de tu ordenador"));
    const c = estado.contacto;
    if (!c) return;
    // El enlace abre el correo con el asunto; al pulsarlo se rellena también el cuerpo con los datos de la incidencia.
    const enlace = el("a", { href: c.mailto, onclick: async (ev) => {
      ev.preventDefault();
      let destino = c.mailto;
      try { destino = (await datosIncidencia()).mailto; } catch (e) { /* sin cuerpo, pero el correo se abre igual */ }
      window.location.href = destino;
    } }, c.correo);
    const boton = el("button", { type: "button", clase: "btn suave pie-incidencia", onclick: () => protegido(async () => { await copiar((await datosIncidencia()).texto, boton); }) }, c.boton);
    pie.append(el("span", { clase: "pie-contacto" }, c.invitacion + " ", enlace), boton);
  }

  function datosIncidencia() {
    return api("/api/incidencia", { pantalla: (location.hash || "#inicio").slice(1), error: ultimoError });
  }

  function campo(etiqueta, control, ayuda, idControl) {
    return el("div", { clase: "campo" }, el("label", { for: idControl || control.id }, etiqueta), control, ayuda ? el("p", { clase: "ayuda" }, ayuda) : null);
  }

  // ---------------------------------------------------------------- Perfil
  const esUrl = (r) => /^(https?:\/\/|git@)/i.test(r);
  const urlNormal = (u) => String(u || "").trim().toLowerCase().replace(/\.git$/, "").replace(/\/+$/, "");

  // Los proyectos: los repos públicos del usuario de GitHub para marcar o desmarcar, y otros (carpetas o repos de otra cuenta).
  function selectorDeProyectos(usuarioInput, iniciales) {
    let seleccion = (iniciales || []).slice();
    let cargados = [];
    let peticion = 0;
    const estadoGh = el("p", { clase: "ayuda", "aria-live": "polite" });
    const listaGh = el("ul", { clase: "repos-gh" });
    const listaOtros = el("ul", { clase: "lista compacta" });
    const nuevo = el("input", { type: "text", id: "f-repo-otro", "aria-label": "Otro proyecto: carpeta de tu ordenador o repo de otra cuenta", placeholder: "https://github.com/otra-cuenta/proyecto o C:\\Proyectos\\mi-proyecto", autocomplete: "off" });
    const anadir = el("button", { type: "button", clase: "btn suave" }, "Añadir");
    const carpeta = el("button", { type: "button", clase: "btn suave" }, "Elegir carpeta…");
    const marcado = (url) => seleccion.some((r) => urlNormal(r) === urlNormal(url));

    function pintarGh() {
      vaciar(listaGh);
      for (const r of cargados) {
        const id = "gh-" + r.nombre.replace(/[^\w-]/g, "_");
        const caja = el("input", { type: "checkbox", id, checked: marcado(r.url) });
        caja.addEventListener("change", () => {
          if (caja.checked) { if (!marcado(r.url)) seleccion.push(r.url); }
          else seleccion = seleccion.filter((x) => urlNormal(x) !== urlNormal(r.url));
          pintarOtros();
        });
        listaGh.append(el("li", { clase: marcado(r.url) ? "marcado" : "" },
          el("label", { for: id, clase: "repo-gh" }, caja,
            el("span", { clase: "repo-texto" }, el("b", {}, r.nombre),
              r.descripcion ? el("span", { clase: "ayuda" }, r.descripcion) : null,
              el("span", { clase: "repo-meta" }, [r.lenguaje, r.estrellas ? "★ " + r.estrellas : "", r.bifurcacion ? "bifurcación" : "", r.archivado ? "archivado" : "",
                r.actualizado ? "actualizado " + r.actualizado : ""].filter(Boolean).join(" · "))))));
      }
    }
    function pintarOtros() {
      vaciar(listaOtros);
      const otros = seleccion.filter((r) => !cargados.some((c) => urlNormal(c.url) === urlNormal(r)));
      for (const r of otros) {
        listaOtros.append(el("li", {}, el("span", { clase: "nombre" }, r), el("span", { clase: "acciones" },
          el("button", { type: "button", clase: "btn suave", onclick: () => { seleccion = seleccion.filter((x) => x !== r); pintarOtros(); } }, "Quitar"))));
      }
      if (!otros.length) listaOtros.append(el("li", { clase: "vacio" }, "Ninguno."));
      pintarGh();
    }
    async function cargar() {
      const usuario = usuarioInput.value.trim().replace(/^@/, "").replace(/\/+$/, "").split("/").pop();
      const yo = ++peticion;
      if (!usuario) { cargados = []; estadoGh.textContent = "Escribe tu usuario de GitHub y te enseño tus repos para que marques los que quieres enseñar."; pintarOtros(); return; }
      estadoGh.textContent = "Buscando los repos de " + usuario + " en GitHub…";
      try {
        const r = await api("/api/github/repos?usuario=" + encodeURIComponent(usuario));
        if (yo !== peticion) return;
        cargados = r.repos.slice().sort((a, b) => (a.bifurcacion || a.archivado) - (b.bifurcacion || b.archivado));
        estadoGh.textContent = cargados.length
          ? plural(cargados.length, "repo público", "repos públicos") + " de " + r.usuario + ". Marca los 2 o 3 que enseñarías en una entrevista."
          : r.usuario + " no tiene repos públicos todavía. Sube tu mejor proyecto a GitHub o añade su carpeta abajo.";
      } catch (e) {
        if (yo !== peticion) return;
        cargados = [];
        estadoGh.textContent = e.message;
      }
      pintarOtros();
    }
    let espera = null;
    usuarioInput.addEventListener("input", () => { clearTimeout(espera); espera = setTimeout(cargar, 600); });
    anadir.addEventListener("click", () => {
      const v = nuevo.value.trim().replace(/^["']|["']$/g, "");
      if (!v) return;
      if (!seleccion.includes(v)) seleccion.push(v);
      nuevo.value = "";
      pintarOtros();
    });
    nuevo.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); anadir.click(); } });
    carpeta.addEventListener("click", async () => {
      bloquear(carpeta, true);
      const r = await protegido(() => api("/api/repos/carpeta", {}));
      bloquear(carpeta, false);
      if (r && r.ruta && !seleccion.includes(r.ruta)) { seleccion.push(r.ruta); pintarOtros(); }
    });
    cargar();
    const nodo = el("div", { clase: "proyectos-perfil" }, estadoGh, listaGh,
      el("p", { clase: "ayuda" }, "Otros proyectos (una carpeta de tu ordenador o un repo de otra cuenta):"), listaOtros,
      el("div", { clase: "fila" }, nuevo, anadir, carpeta));
    return { nodo, valores: () => seleccion.slice() };
  }

  function formularioPerfil(v, textoBoton, principal, alGuardar) {
    const nombre = el("input", { type: "text", id: "f-nombre", valor: v.nombre || "", autocomplete: "name", required: true });
    const formacion = el("select", { id: "f-formacion" }, Object.entries(estado.formaciones).map(([id, texto]) => el("option", { value: id, selected: id === v.formacion }, texto)));
    const stack = multiselector("f-stack", estado.tecnologias, v.stack || [], { nuevos: true, placeholder: "Escribe: java, react, spring…" });
    const ciudades = multiselector("f-ciudad", estado.ciudades, v.ciudades || [], { nuevos: true, placeholder: "Escribe: Madrid, Remoto…" });
    const github = el("input", { type: "text", id: "f-github", valor: v.github || "", autocomplete: "off", placeholder: "tu-usuario" });
    const horas = el("input", { type: "number", id: "f-horas", min: "1", max: "40", valor: String(v.horas_semana || 10) });
    const tratamiento = el("select", { id: "f-tratamiento" }, Object.entries(estado.tratamientos).map(([id, texto]) => el("option", { value: id, selected: id === (v.tratamiento || "ambos") }, texto)));
    const novato = el("input", { type: "checkbox", id: "f-novato", checked: !!v.novato });
    const proyectos = selectorDeProyectos(github, v.repos || []);
    const boton = el("button", { type: "submit", clase: principal ? "btn principal" : "btn" }, textoBoton);
    const form = el("form", { novalidate: true },
      el("div", { clase: "rejilla" }, campo("1. ¿Cómo te llamas?", nombre), campo("2. ¿Qué formación tienes?", formacion)),
      campo("3. ¿Qué tecnologías quieres destacar?", stack.nodo, "Las que quieres que vea quien te evalúe. Elige de la lista o escribe una que no esté y pulsa Enter. Mejor 4 a 8 que veinte.", "f-stack"),
      campo("4. ¿En qué ciudades buscas trabajo?", ciudades.nodo, "Puedes elegir varias, y «Remoto». Las uso para buscar ofertas y empresas.", "f-ciudad"),
      campo("5. ¿Cuál es tu usuario de GitHub?", github, "Lo que va después de github.com/. Déjalo vacío si no tienes (créalo en github.com: es gratis)."),
      el("div", { clase: "campo" }, el("p", { clase: "etiqueta" }, "6. ¿Qué proyectos quieres que revise? (los que enseñarías a una empresa)"), proyectos.nodo),
      el("div", { clase: "rejilla" }, campo("7. ¿Cuántas horas por semana puedes dedicarle?", horas),
        campo("8. ¿Cómo quieres que te nombre en LinkedIn?", tratamiento, "Para tu titular y tu «Acerca de»: «Desarrolladora backend junior», «Desarrollador…» o «Perfil de desarrollo…».")),
      el("div", { clase: "campo" }, el("p", { clase: "etiqueta" }, "9. ¿Estás empezando?"),
        el("label", { for: "f-novato", clase: "casilla" }, novato, "Estoy empezando"),
        el("p", { clase: "ayuda" }, "Te explico las palabras técnicas (CI, lockfile, endpoint…), empiezo por lo que ya tienes bien, te propongo metas pequeñas y dejo la entrevista en las 5 preguntas más probables.")),
      el("div", { clase: "fila" }, boton));
    form.addEventListener("submit", async (ev) => {
      ev.preventDefault();
      bloquear(boton, true);
      const r = await protegido(() => api("/api/inicio", {
        nombre: nombre.value, formacion: formacion.value, stack: stack.valores(), ciudades: ciudades.valores(),
        github: github.value, repos: proyectos.valores(), horas_semana: horas.value, tratamiento: tratamiento.value, novato: novato.checked }));
      bloquear(boton, false);
      if (r) {
        await recargar();
        avisar((r.github_cambiado ? "Guardado. Has cambiado de usuario de GitHub: vuelve a revisar tu GitHub para ver el nuevo perfil." : "Guardado.")
          + (r.linkedin_por_regenerar ? " Los textos de LinkedIn se hicieron con tus datos de antes: vuelve a revisar tu LinkedIn para regenerarlos." : ""), "ok");
        if (alGuardar) alGuardar(r);
      }
    });
    return form;
  }

  function pintarPerfil() {
    const p = vaciar($("p-perfil"));
    p.append(el("h2", {}, "Mi perfil"));
    if (!estado.hay_candidatura) return sinCandidatura(p);
    p.append(el("p", { clase: "intro" }, "Lo que usa Filtro Junior para revisarte, buscarte ofertas y preparar tus mensajes. Cámbialo cuando quieras: se guarda en tu carpeta mi-candidatura."),
      el("div", { clase: "tarjeta" }, formularioPerfil(estado.candidatura, "Guardar cambios", true)));
  }

  // ---------------------------------------------------------------- Inicio
  // Lo que falta para completar la nota, con un botón que lleva a donde se hace (y, si hace falta, a la web de fuera).
  const COMO_COMPLETAR = {
    cv: { texto: "Sube tu CV (PDF, Word o texto) y te digo qué arreglar.", ir: [["#cv", "Subir mi CV"]] },
    proyectos: { texto: "Marca en tu perfil los 2 o 3 proyectos que enseñarías en una entrevista.", ir: [["#perfil", "Elegir mis proyectos"], ["#proyectos", "Ver Mis proyectos"]] },
    github: { texto: "Escribe tu usuario de GitHub en tu perfil.", ir: [["#perfil", "Poner mi usuario"]], web: [[WEB.githubNuevo, "Crear una cuenta en GitHub"]] },
    linkedin: { texto: "Mientras LinkedIn prepara tu archivo de datos, sube el PDF de tu perfil: tarda un minuto.", ir: [["#linkedin", "Revisar mi LinkedIn"]],
                web: [[WEB.linkedinDatos, "Pedir mis datos a LinkedIn"], [WEB.linkedinPerfil, "Abrir mi perfil (Más → Guardar en PDF)"]] },
    encaje: { texto: "Busca ofertas junior o pega una que te guste: te digo cuánto encajas.", ir: [["#ofertas", "Buscar ofertas"]] },
    coherencia: { texto: "Con tu CV y tus proyectos subidos, compruebo que lo que dices lo demuestras.", ir: [["#cv", "Subir mi CV"], ["#perfil", "Elegir mis proyectos"]] },
  };

  // Los primeros pasos, en orden y con una marca en los que ya has dado.
  function primerosPasos() {
    const cv = !!(estado.cv && !estado.cv.problema);
    const proyectos = !!(estado.candidatura && estado.candidatura.repos && estado.candidatura.repos.length);
    const pasos = [
      [cv, estado.cv && estado.cv.problema ? "Sube otro CV: el que tienes no se puede leer" : "Sube tu CV", "#cv", "Ir a Mi CV"],
      [proyectos, "Añade los proyectos que enseñarías a una empresa", "#perfil", "Ir a mi perfil"],
      [estado.ofertas.length > 0, "Opcional: guarda una oferta que te interese, para ver cuánto encajas", "#ofertas", "Ir a Ofertas"],
    ];
    const lista = el("ul", { clase: "pasos primeros" }, pasos.map(([hecho, texto, ir, boton]) => el("li", { clase: hecho ? "hecho" : "" },
      el("span", { clase: "paso-nombre" }, texto, hecho ? el("span", { clase: "visualmente-oculto" }, " (hecho)") : null), hecho ? null : el("a", { clase: "btn suave", href: ir }, boton))));
    return el("div", { clase: "aviso falta" }, el("b", {}, "Tus primeros pasos:"), lista);
  }

  function bloqueFalta(falta) {
    const caja = el("div", { clase: "aviso falta" }, el("b", {}, "Para completar tu nota falta:"));
    const lista = el("ul", { clase: "pasos" });
    for (const f of falta) {
      let como = COMO_COMPLETAR[f.area] || { texto: f.arreglo, ir: [] };
      if (f.area === "cv" && estado.cv && estado.cv.problema) como = { texto: "Tu CV está subido pero no se puede leer: sube otro (PDF con texto, Word o .txt).", ir: [["#cv", "Subir otro CV"]] };
      lista.append(el("li", {}, el("span", { clase: "paso-nombre" }, f.nombre), el("span", {}, como.texto),
        el("span", { clase: "paso-acciones" },
          (como.ir || []).map(([href, texto]) => el("a", { clase: "btn suave", href }, texto)),
          (como.web || []).map(([href, texto]) => fuera(href, texto + " ↗", "btn suave")))));
    }
    caja.append(lista);
    return caja;
  }

  function resumenPlan(plan) {
    const caja = el("div", {});
    if (plan.nota >= 0) {
      caja.append(el("div", { clase: "nota-grande" }, anilloNota(plan.nota),
        el("div", {}, el("p", { clase: "letra" }, (plan.letra ? plan.letra + " · " : "") + plan.etiqueta), el("p", { clase: "ayuda" }, "Plan del " + plan.fecha))));
      if (plan.resumen) caja.append(el("p", {}, plan.resumen));
    } else {
      caja.append(el("p", {}, plan.resumen || "Todavía no he podido analizar nada."));
    }
    const pr = plan.progreso;
    if (pr) {
      const cambio = pr.delta === null || pr.delta === 0 ? "sin cambios" : (pr.delta > 0 ? "+" + pr.delta : String(pr.delta));
      const clase = pr.delta > 0 ? "sube" : pr.delta < 0 ? "baja" : "";
      caja.append(el("p", {}, "Desde la última vez (", pr.anterior >= 0 ? pr.anterior : "—", " → ", plan.nota >= 0 ? plan.nota : "—", "): ", el("span", { clase }, cambio),
        pr.resueltas.length ? ". Resuelto: " + pr.resueltas.join("; ") : "", pr.nuevas.length ? ". Nuevo: " + pr.nuevas.join("; ") : "", "."));
    }
    const novato = estado.candidatura && estado.candidatura.novato;
    if (novato && plan.bien && plan.bien.length) {
      caja.append(el("div", { clase: "bien" }, el("h3", {}, "Lo que ya tienes bien"),
        el("ul", { clase: "simple" }, plan.bien.map((b) => el("li", {}, b.titulo, el("span", { clase: "ayuda" }, " · " + b.area)))),
        el("p", { clase: "ayuda" }, "Eso ya suma. Ahora, lo que falta, poco a poco.")));
    }
    if (novato && plan.meta) {
      caja.append(el("div", { clase: "bien" }, el("h3", {}, "Tu meta de esta semana"), el("p", {}, plan.meta.texto),
        el("ul", { clase: "simple" }, plan.meta.tareas.map((t) => el("li", {}, t.titulo, el("span", { clase: "ayuda" }, " · " + t.horas + " h")))),
        el("p", { clase: "ayuda" }, "Con eso ya has avanzado. Lo demás puede esperar a la semana que viene.")));
    }
    if (plan.siguiente) {
      caja.append(el("div", { clase: "siguiente" }, el("p", { clase: "antetitulo" }, "Tu siguiente paso"), el("h3", {}, plan.siguiente.titulo),
        plan.siguiente.por_que ? el("p", {}, plan.siguiente.por_que) : null, plan.siguiente.como ? el("p", {}, el("b", {}, "Cómo: "), plan.siguiente.como) : null,
        el("p", { clase: "ayuda" }, "Unas " + plan.siguiente.horas + " h. El plan completo está debajo.")));
    } else if (plan.nota >= 0) {
      caja.append(el("p", {}, "No te queda nada pendiente. Buen trabajo."));
    }
    if (plan.falta && plan.falta.length) caja.append(bloqueFalta(plan.falta));
    if (plan.candidaturas) caja.append(resumenCandidaturas(plan.candidaturas));
    if (plan.coherencia) caja.append(resumenCoherencia(plan.coherencia));
    return caja;
  }

  // «Esta semana en tus candidaturas»: no suma horas ni nota; lo vencido va destacado sin coral.
  function resumenCandidaturas(ca) {
    const caja = el("div", { clase: "coherencia" }, el("h3", {}, "Esta semana en tus candidaturas"));
    if (ca.vencida) caja.append(el("div", { clase: "accion vencida" }, el("h4", {}, ca.vencida.accion + " · " + ca.vencida.empresa), el("p", {}, ca.vencida.explicacion)));
    if (ca.acciones.length) {
      caja.append(el("p", {}, ca.acciones.length + " cosa" + (ca.acciones.length === 1 ? "" : "s") + " que hacer" + (ca.mensajes ? " (" + ca.mensajes + " mensaje" + (ca.mensajes === 1 ? "" : "s") + " que enviar)" : "") + "."),
        el("ul", { clase: "simple" }, ca.acciones.slice(0, 5).map((a) => el("li", {}, a.accion + " · " + a.empresa))));
    } else caja.append(el("p", {}, "Esta semana no te toca nada " + (ca.total === 1 ? "en tu única candidatura" : "en tus " + ca.total + " candidaturas") + "."));
    caja.append(el("p", { clase: "ayuda" }, el("a", { href: "#candidaturas" }, "Ver mis candidaturas y los mensajes")));
    return caja;
  }

  // Coherencia entre el CV y los repos: lo que dices y no demuestras, y lo que demuestras y no dices.
  function resumenCoherencia(co) {
    // Sin nulos: `append` pintaría un null como el texto «null».
    const lista = (titulo, items) => items && items.length
      ? [el("p", { clase: "ayuda" }, titulo), el("ul", { clase: "simple" }, items.slice(0, 4).map((x) => el("li", {}, x))),
        items.length > 4 ? el("p", { clase: "ayuda" }, "… y " + (items.length - 4) + " más en el plan completo.") : null].filter(Boolean)
      : [];
    const caja = el("div", { clase: "coherencia" },
      el("h3", {}, "Coherencia entre tu CV y tus repos"),
      el("p", {}, co.total ? (co.respaldadas + " de las " + co.total + " cosas que dice tu CV las demuestran tus repos (" + co.nota + " %).") : "Tu CV no afirma nada que un repo pueda demostrar."));
    caja.append(...lista("Lo que dices y no demuestras:", co.dices_sin_demostrar), ...lista("Lo que demuestras y no dices:", co.demuestras_sin_decir),
      ...lista("Enlaces por arreglar:", (co.enlaces_propuestos || []).concat(co.enlaces_sin_poner || [])));
    return caja;
  }

  function pintarInicio() {
    const p = vaciar($("p-inicio"));
    p.append(el("h2", {}, estado.hay_candidatura ? "Hola, " + estado.candidatura.nombre : "Bienvenida o bienvenido a Filtro Junior"));
    if (!estado.hay_candidatura) {
      p.append(el("p", { clase: "intro" }, "Revisa tu CV, tus proyectos y tu GitHub como lo haría quien te evalúa, te busca ofertas junior y te dice qué hacer cada semana. Todo se hace en tu ordenador. Empecemos con unas pocas preguntas."));
      if (estado.error_candidatura) p.append(el("div", { clase: "aviso error" }, estado.error_candidatura));
      p.append(el("div", { clase: "tarjeta" }, formularioPerfil({ formacion: "fp", horas_semana: 10 }, "Guardar y empezar", true, () => { location.hash = "#cv"; })));
      return;
    }
    const progreso = el("div", {});
    const boton = el("button", { type: "button", clase: "btn principal" }, "Actualizar mi plan");
    const marco = el("div", {});
    boton.addEventListener("click", async () => {
      avisar("");
      try {
        const r = await conBoton(boton, progreso, "Revisando tu CV, tus proyectos y tu GitHub…", "/api/plan/actualizar");
        await recargar();
        avisar("Plan actualizado: tu nota es " + (r && r.nota >= 0 ? r.nota : "—") + ".", "ok");
      } catch (e) { avisar(e.message); }
    });
    if (estado.plan) {
      if (estado.plan.desactualizado) {
        p.append(el("div", { clase: "aviso", role: "status" }, el("b", {}, "Has cambiado cosas desde este plan. "),
          "Tu nota y tus pasos no las cuentan todavía: pulsa «Actualizar mi plan» para verlas reflejadas."));
      }
      p.append(el("div", { clase: "tarjeta" }, resumenPlan(estado.plan)));
    } else {
      p.append(el("p", { clase: "intro" }, "Todavía no tienes plan. Te falta poco: sigue estos pasos y pulsa el botón de abajo; te diré tu nota y qué arreglar primero."));
      p.append(primerosPasos());
    }
    p.append(el("div", { clase: "fila" }, boton, el("a", { clase: "btn suave", href: "#perfil" }, "Cambiar mis datos")), progreso);
    if (estado.plan) {
      const detalles = el("details", {}, el("summary", {}, "Ver el plan completo"), marco);
      detalles.addEventListener("toggle", () => { if (detalles.open) informe(marco, "plan"); });
      p.append(detalles);
    }
  }

  // ---------------------------------------------------------------- Mi CV
  async function subirCV(archivo, progreso, botones) {
    if (!archivo) return;
    avisar("");
    botones.forEach((b) => bloquear(b, true));
    const pintar = cajaProgreso(progreso, "Leyendo tu CV…");
    pintar([archivo.name]);
    try {
      const r = await api("/api/cv/subir?nombre=" + encodeURIComponent(archivo.name), undefined, { post: true, crudo: archivo });
      await recargar();
      if (r.problema) avisar(r.problema); else avisar("CV subido: " + r.cv + ".", "ok");
    } catch (e) { avisar(e.message); }
    finally { vaciar(progreso); botones.forEach((b) => bloquear(b, false)); }
  }

  function pintarCV() {
    const p = vaciar($("p-cv"));
    p.append(el("h2", {}, "Mi CV"));
    if (!estado.hay_candidatura) return sinCandidatura(p);
    const progreso = el("div", {});
    const selector = el("input", { type: "file", id: "archivo-cv", "aria-label": "Elegir el archivo de tu CV", accept: ".pdf,.docx,.txt,.md", clase: "visualmente-oculto", tabindex: "-1" });
    const elegir = el("button", { type: "button", clase: "btn principal" }, estado.cv ? "Subir otro CV" : "Elegir mi CV");
    elegir.addEventListener("click", () => selector.click());
    selector.addEventListener("change", () => {
      const archivo = selector.files[0];
      subirCV(archivo, progreso, [elegir]).finally(() => { selector.value = ""; });      // se vacía al terminar, no mientras se sube
    });
    const zona = zonaDeArrastre(elegir, "o suelta aquí el archivo (PDF, Word, .txt o .md)", (f) => subirCV(f, progreso, [elegir]));
    p.append(el("p", { clase: "intro" }, estado.cv ? "Tu CV es " : "Todavía no has subido tu CV.", estado.cv ? el("b", {}, estado.cv.nombre) : null,
      estado.cv ? ". Se guarda una copia en tu carpeta mi-candidatura; el original no se toca." : ""), zona, selector, progreso);
    if (!estado.cv) p.append(el("p", { clase: "ayuda" }, "¿No tienes CV o quieres empezar de cero? Tienes plantillas listas en ", el("a", { href: "#plantillas" }, "Plantillas"), "."));

    // Un CV que no se puede leer deja su problema fijo en la pantalla; un CV sin informe (lo copió la terminal) se revisa con un botón.
    if (estado.cv && estado.cv.problema) {
      p.append(el("div", { clase: "aviso error", role: "alert" }, el("b", {}, "No puedo leer tu CV. "), estado.cv.problema));
    }
    if (estado.cv && estado.cv.por_revisar) {
      const revisar = el("button", { type: "button", clase: "btn suave" }, "Revisar mi CV");
      const espera = el("div", {});
      revisar.addEventListener("click", async () => {
        avisar("");
        bloquear(revisar, true);
        const pintar = cajaProgreso(espera, "Leyendo tu CV…");
        pintar([estado.cv.nombre]);
        try {
          const r = await api("/api/cv/revisar", {});
          await recargar();
          if (r.problema) avisar(r.problema);
        } catch (e) { avisar(e.message); }
        finally { vaciar(espera); bloquear(revisar, false); }
      });
      p.append(el("p", { clase: "ayuda" }, "Estoy revisando este CV…"), revisar, espera);
      if (!window.__cvAutoRevisado) { window.__cvAutoRevisado = true; setTimeout(() => revisar.click(), 50); }
    }
    // El informe del CV incluye «Lo que ve un ATS»: el texto como lo lee un sistema de selección, con sus secciones marcadas.
    if (estado.cv && estado.cv.informe) {
      p.append(el("p", { clase: "ayuda" }, "En el informe, la nota va de 0 a 100; «Tu nota subiría a…» es lo que tendrías si arreglas todo, y cada «+N» son los puntos de esos 100 que ganas con ese arreglo."));
      p.append(el("p", { clase: "ayuda" }, "Abajo, tu informe. Al final tiene «Lo que ve un ATS»: tu CV como texto plano, con las secciones que detecta. ",
        "Para compararlo con una oferta, ve a ", el("a", { href: "#ofertas" }, "Ofertas"), "."));
    }
    if (estado.cv && estado.cv.informe) p.append(bloqueProfundo("cv"));
    const visor = el("div", { id: "visor-cv" });
    p.append(visor);
    if (estado.cv && estado.cv.informe) informe(visor, "cv");
  }

  // ---------------------------------------------------------------- Ofertas
  const TEXTO_CUBO = { top: "Buena para ti", revisar: "Revísala", descartada: "Descartada" };
  const TEXTO_MODALIDAD = { remoto: "Remoto", hibrido: "Híbrido", presencial: "Presencial", desconocida: "" };
  let busqueda = null;   // la última respuesta de /api/busqueda (la comparten Ofertas y Empresas)

  async function cargarBusqueda() {
    try { busqueda = await api("/api/busqueda"); } catch (e) { busqueda = null; }
    pintarResultados();
    pintarEmpresasEncontradas();
  }

  function chipsDeSenales(senales) {
    const hay = (n, un, varios) => n ? el("span", { clase: "chip" }, n + " " + (n === 1 ? un : varios)) : null;
    return [hay(senales.alerta, "alerta", "alertas"), hay(senales.info, "aviso", "avisos"), hay(senales.positiva, "buena señal", "buenas señales")];
  }

  function chipCandidatura(ca) {
    return ca ? el("span", { clase: "chip estado-" + ca.estado }, "Candidatura: " + ca.estado_texto) : null;
  }

  // Botones «Ya me he presentado» y «Para presentarme»: apuntan la candidatura sin escribir nada.
  function botonesCandidatura(ca, ruta, cuerpo, nombre) {
    const apuntar = async (estadoNuevo, boton) => {
      bloquear(boton, true);
      const r = await protegido(() => api(ruta, Object.assign({ estado: estadoNuevo }, cuerpo)));
      bloquear(boton, false);
      if (!r) return;
      await cargarBusqueda();
      pintarCandidaturas();
      avisar((r.nueva ? "Apuntada en tus candidaturas: " : "Actualizada en tus candidaturas: ") + nombre + " (" + r.estado_texto + ").", "ok");
    };
    const enviada = ca && ca.estado !== "por-enviar";
    return [
      enviada ? null : el("button", { type: "button", clase: "btn", title: "La apunta como enviada y te recuerda cuándo hacer el seguimiento", onclick: (e) => apuntar("enviada", e.currentTarget) }, "Ya me he presentado"),
      ca ? null : el("button", { type: "button", clase: "btn suave", title: "La apunta como pendiente de enviar; la verás en «Esta semana» hasta que la envíes", onclick: (e) => apuntar("por-enviar", e.currentTarget) }, "Apuntar para presentarme"),
    ];
  }

  function tarjetaOferta(o) {
    const portal = (busqueda.portales.find((x) => x.id === o.portal) || {}).nombre || o.portal;
    const modo = TEXTO_MODALIDAD[o.modalidad] && !normal(o.ubicacion).includes(normal(TEXTO_MODALIDAD[o.modalidad])) ? TEXTO_MODALIDAD[o.modalidad] : "";
    const datos = [o.ubicacion, modo, o.salario_texto, o.publicada ? "publicada " + o.publicada : ""].filter(Boolean).join(" · ");
    const ver = o.clave
      ? el("button", { type: "button", clase: "btn suave", onclick: () => informe($("visor-oferta"), o.clave) }, "Ver radiografía y encaje")
      : el("button", { type: "button", clase: "btn suave", onclick: async (e) => {
          const b = e.currentTarget;
          bloquear(b, true); b.textContent = "Leyendo la oferta…";
          const r = await protegido(() => api("/api/busqueda/guardar", { id: o.id }));
          bloquear(b, false); b.textContent = "Guardar y analizar";
          if (!r) return;
          await recargar();
          avisar(r.problema || "Oferta guardada: abajo tienes su radiografía.", r.problema && !r.problema.startsWith("Oferta guardada") ? "error" : "ok");
          informe($("visor-oferta"), r.clave);
        } }, "Guardar y analizar");
    ver.title = o.clave ? "" : "Guarda la oferta en tu lista y mira cuánto encaja con tu CV";
    return el("li", { clase: "oferta cubo-" + o.cubo },
      el("div", { clase: "oferta-cabeza" },
        el("span", { clase: "puntos", title: "Puntuación de la búsqueda sobre 100: lo buena que es para un junior más lo que encaja con tu stack. Al guardarla se calcula el encaje con tu CV, que puede ser otro número." }, o.puntuacion + "/100"),
        el("div", {}, el("p", { clase: "nombre" }, o.titulo), el("p", { clase: "empresa" }, o.empresa || "Empresa sin nombre", " · ", portal))),
      el("div", { clase: "chips" }, el("span", { clase: "chip cubo" }, TEXTO_CUBO[o.cubo]), datos ? el("span", { clase: "chip claro" }, datos) : null,
        (o.tus_tecnologias || []).map((t) => el("span", { clase: "chip tuya" }, "✓ " + t)), chipCandidatura(o.candidatura),
        o.radiografia ? chipsDeSenales(o.radiografia.senales || {}) : null,
        o.radiografia && o.radiografia.encaje !== null && o.radiografia.encaje !== undefined ? el("span", { clase: "chip" }, "encaje con tu CV " + Math.round(o.radiografia.encaje) + " %") : null),
      o.descarte ? el("p", { clase: "ayuda" }, o.descarte) : null,
      o.a_favor && o.a_favor.length ? el("p", { clase: "ayuda" }, "A favor: " + o.a_favor.join(", ") + ".") : null,
      o.revisar && o.revisar.length ? el("p", { clase: "ayuda" }, "Ojo: " + o.revisar.join("; ") + ".") : null,
      o.resumen ? el("details", { clase: "resumen" }, el("summary", {}, "Leer el resumen"), el("p", {}, o.resumen)) : null,
      el("div", { clase: "acciones" }, fuera(o.url, "Abrir en " + portal + " ↗", "btn suave"), ver, botonesCandidatura(o.candidatura, "/api/busqueda/candidatura", { id: o.id }, o.empresa || o.titulo)));
  }

  function pintarResultados() {
    const caja = $("resultados-busqueda");
    if (!caja) return;
    vaciar(caja);
    if (!busqueda || !busqueda.busqueda) {
      caja.append(el("p", { clase: "ayuda" }, "Todavía no has buscado. Elige tus tecnologías y ciudades y pulsa «Buscar ofertas»: tarda menos de un minuto."));
      return;
    }
    const b = busqueda.busqueda;
    const validas = b.ofertas.filter((o) => o.cubo !== "descartada");
    const descartadas = b.ofertas.filter((o) => o.cubo === "descartada");
    caja.append(el("p", { clase: "intro" }, b.resumen),
      el("p", { clase: "ayuda" }, "Búsqueda del " + String(b.fecha).slice(0, 16).replace("T", " ") + " · " + (b.stack.join(", ") || "sin stack") + " · " + (b.ciudades.join(", ") || "cualquier sitio")
        + ". " + Object.values(b.por_portal).map((x) => x.error || x.nombre + ": " + x.ofertas).join(" · ") + "."));
    if (validas.length) caja.append(el("p", { clase: "ayuda" }, "En cada oferta: «Guardar y analizar» la guarda y mira cuánto encaja con tu CV (no la apunta como candidatura). «Ya me he presentado» la apunta como enviada. «Apuntar para presentarme» la apunta como pendiente y te la recuerda en «Esta semana» hasta que la envíes. El número grande es la puntuación de la búsqueda (sobre 100): mezcla lo buena que es para un junior con lo que encaja con tu stack; al guardarla se calcula el encaje con tu CV, que puede ser otro número."),
      el("ul", { clase: "lista ofertas" }, validas.map(tarjetaOferta)));
    if (descartadas.length) {
      caja.append(el("details", {}, el("summary", {}, descartadas.length === 1 ? "Ver la descartada y por qué" : "Ver las " + descartadas.length + " descartadas y por qué"),
        el("ul", { clase: "lista ofertas" }, descartadas.map(tarjetaOferta))));
    }
  }

  function bloqueBuscar() {
    const c = estado.candidatura;
    const tecnologias = multiselector("bu-stack", estado.tecnologias, c.stack, { nuevos: true });
    const ciudades = multiselector("bu-ciudad", estado.ciudades, c.ciudades, { nuevos: true });
    const buscar = el("button", { type: "button", clase: "btn principal" }, "Buscar ofertas");
    const progreso = el("div", {});
    buscar.addEventListener("click", async () => {
      avisar("");
      try {
        const r = await conBoton(buscar, progreso, "Buscando ofertas junior en Tecnoempleo, Manfred y Himalayas…", "/api/busqueda/buscar",
          { tecnologias: tecnologias.valores(), ciudades: ciudades.valores() });
        await recargar();
        avisar(r.resumen + (r.errores.length ? " " + r.errores.join(" ") : ""), "ok");
      } catch (e) { avisar(e.message); }
    });
    return el("div", { clase: "tarjeta" }, el("h3", {}, "Buscar ofertas junior"),
      el("p", { clase: "ayuda" }, "Busco en Tecnoempleo, Manfred y Himalayas (remoto), descarto lo que no es para junior (senior, más de 2 años, ofertas viejas o que no son de programación) y te ordeno el resto por lo que te conviene."),
      el("div", { clase: "rejilla" }, campo("Tecnologías", tecnologias.nodo, "Las de tu perfil; cámbialas para esta búsqueda.", "bu-stack"),
        campo("Ciudades", ciudades.nodo, "Añade «Remoto» para ver también ofertas en remoto.", "bu-ciudad")),
      el("div", { clase: "fila" }, buscar), progreso);
  }

  function pintarOfertas() {
    const p = vaciar($("p-ofertas"));
    p.append(el("h2", {}, "Ofertas"));
    if (!estado.hay_candidatura) return sinCandidatura(p);
    const visor = el("div", { id: "visor-oferta" });
    const mostrarEn = (clave) => informe($("visor-oferta"), clave);
    p.append(el("p", { clase: "intro" }, "Te busco ofertas junior y te cuento qué piden de verdad, qué señales tienen y cuánto encajas. Cuando te presentes a una, márcala: queda apuntada en tus candidaturas."),
      bloqueBuscar(), el("div", { id: "resultados-busqueda" }));
    if (!estado.cv) p.append(el("p", { clase: "ayuda" }, "Sin CV verás la radiografía de cada oferta, pero no cuánto encajas con tu CV. Súbelo en ", el("a", { href: "#cv" }, "Mi CV"), "."));

    // Pegar una oferta de cualquier sitio
    const texto = el("textarea", { id: "texto-oferta", placeholder: "Pega aquí el texto completo del anuncio…" });
    const enviar = el("button", { type: "button", clase: "btn" }, "Analizar la oferta");
    enviar.addEventListener("click", async () => {
      bloquear(enviar, true);
      const r = await protegido(() => api("/api/oferta", { texto: texto.value }));
      bloquear(enviar, false);
      if (!r) return;
      texto.value = "";
      await recargar();
      avisar(r.problema || "Oferta guardada.", "ok");
      mostrarEn(r.clave);
    });
    p.append(el("details", { clase: "tarjeta plegable" }, el("summary", {}, "¿Has visto una oferta en otro sitio? Pégala"),
      el("p", { clase: "ayuda" }, "De LinkedIn, InfoJobs, la web de la empresa… Copia el anuncio entero, con la lista de requisitos."),
      el("div", { clase: "campo" }, el("label", { for: "texto-oferta" }, "Texto de la oferta"), texto), el("div", { clase: "fila" }, enviar)));

    p.append(el("h3", {}, "Tus ofertas guardadas (" + estado.ofertas.length + ")"));
    if (estado.ofertas.length) {
      p.append(el("ul", { clase: "lista" }, estado.ofertas.map((o) => el("li", {},
        el("span", { clase: "nombre", title: o.nombre }, o.titulo || o.nombre),
        o.no_programacion ? el("span", { clase: "chip" }, "No es un puesto de programación") : null,
        o.encaje !== null && o.encaje !== undefined ? el("span", { clase: "chip", title: "Cuánto de lo que pide la oferta demuestra tu CV (lo imprescindible pesa el doble; pedir años de experiencia lo limita)" }, "encaje " + Math.round(o.encaje) + " %") : null,
        ...chipsDeSenales(o.senales || {}),
        el("span", { clase: "acciones" },
          o.informe ? el("button", { type: "button", clase: "btn suave", onclick: () => mostrarEn(o.clave) }, "Ver radiografía y encaje") : null,
          el("button", { type: "button", clase: "btn suave", onclick: async () => { if (await protegido(() => api("/api/oferta/quitar", { nombre: o.nombre }))) { await recargar(); } } }, "Quitar"))))));
    } else {
      p.append(el("p", { clase: "ayuda" }, "Todavía no has guardado ninguna. Pulsa «Guardar y analizar» en una oferta de la búsqueda o pega una."));
    }
    const mapa = el("div", { id: "visor-demanda" });
    if (estado.ofertas.length >= 5 && estado.informes.demanda) {
      p.append(el("h3", {}, "Mapa de demanda de tus " + estado.ofertas.length + " ofertas"), mapa);
      informe(mapa, "demanda");
    } else {
      p.append(el("p", { clase: "ayuda demanda-vacia" }, "Con 5 ofertas guardadas verás aquí el mapa de demanda: qué tecnologías se repiten y cuáles te faltan. Llevas " + estado.ofertas.length + "."));
    }
    p.append(visor);
    pintarResultados();
  }

  // ---------------------------------------------------------------- Mis proyectos
  const TEXTO_GRAVEDAD = { critica: "Crítico", alta: "Importante", media: "Mejorable", baja: "Detalle" };

  function tarjetaProyecto(r, progreso, revisarUno) {
    const res = r.resumen;
    const estadoRepo = el("span", { clase: "estado-repo", id: "estado-" + r.clave, "aria-live": "polite" },
      res ? el("span", { clase: "chip nota-" + (res.letra || "").toLowerCase() }, res.nota + "/100 · " + res.etiqueta) : el("span", { clase: "chip claro" }, "Sin revisar"));
    const verBoton = el("button", { type: "button", clase: "btn suave" }, r.informe ? "Ver informe completo" : "Revisar ahora");
    verBoton.addEventListener("click", () => (r.informe ? informe($("visor-proyecto"), r.clave) : revisarUno(r, verBoton)));
    const oferta = el("select", { "aria-label": "Oferta para preparar la entrevista de " + r.nombre }, [el("option", { value: "" }, "Entrevista general (sin una oferta concreta)")]
      .concat(estado.ofertas.filter((o) => !o.no_programacion).map((o) => el("option", { value: o.nombre }, o.titulo || o.nombre))));
    const entrevista = el("button", { type: "button", clase: "btn" }, "Prepárate la entrevista");
    const corta = el("input", { type: "checkbox", id: "corta-" + r.clave, checked: !!(estado.candidatura && estado.candidatura.novato) });
    const cortaEtiqueta = el("label", { for: "corta-" + r.clave, clase: "casilla" }, corta, "Solo las 5 más probables");
    entrevista.addEventListener("click", async () => {
      avisar("");
      try {
        const res2 = await conBoton(entrevista, progreso, "Preparando la entrevista de " + r.nombre + "…", "/api/repos/entrevista", { repo: r.repo, oferta: oferta.value, corta: corta.checked });
        informe($("visor-proyecto"), res2.clave);
        avisar("He preparado " + res2.preguntas + " preguntas para la entrevista de " + r.nombre + ". Abajo tienes el informe, con una chuleta para imprimir.", "ok");
      } catch (e) { avisar(e.message); }
    });
    const pendientes = res && res.pendientes && res.pendientes.length
      ? el("div", { clase: "pendientes" }, el("p", { clase: "ayuda" }, "Lo primero que arreglaría en " + r.nombre
          + (Math.max(res.total_pendientes || 0, res.pendientes.length) > Math.min(3, res.pendientes.length)
            ? " (" + Math.min(3, res.pendientes.length) + " de " + Math.max(res.total_pendientes || 0, res.pendientes.length) + "; el resto, en el informe completo)" : "") + ":"),
        el("ol", { clase: "simple numerada" }, res.pendientes.slice(0, 3).map((h) => el("li", {},
          el("b", {}, h.titulo), h.critico ? el("span", { clase: "chip alerta" }, "Crítico") : el("span", { clase: "chip claro" }, TEXTO_GRAVEDAD[h.gravedad] || h.gravedad),
          h.puntos ? el("span", { clase: "ayuda" }, " +" + h.puntos + " puntos (sobre 100)") : null, el("br", {}), el("span", { clase: "ayuda" }, h.detalle)))))
      : (res ? el("p", { clase: "ayuda" }, "Nada importante que arreglar en este proyecto.") : null);
    const enCodigo = res && res.en_tu_codigo && res.en_tu_codigo.length
      ? el("div", { clase: "pendientes" }, el("p", { clase: "ayuda" }, "En tu código (lo que te marcaría quien lo revise; no cambia la nota):"),
        el("ul", { clase: "simple" }, res.en_tu_codigo.map((x) => el("li", {}, el("b", {}, x.titulo), " ", el("code", {}, x.donde)))))
      : null;
    return el("li", { clase: "proyecto", id: "proyecto-" + r.clave }, el("span", { clase: "nombre" }, r.nombre), r.url ? el("span", { clase: "chip" }, "GitHub") : null, estadoRepo,
      el("span", { clase: "acciones" }, verBoton, r.informe ? el("button", { type: "button", clase: "btn suave", onclick: (e) => revisarUno(r, e.currentTarget) }, "Volver a revisar") : null,
        el("button", { type: "button", clase: "btn suave", onclick: async () => { if (await protegido(() => api("/api/repos/quitar", { repo: r.repo }))) await recargar(); } }, "Quitar")),
      pendientes, enCodigo,
      el("div", { clase: "selector-oferta" }, entrevista, oferta), cortaEtiqueta,
      el("p", { clase: "ruta" }, r.repo));
  }

  // Pinta el estado de cada proyecto mientras «Revisar todos» va por ellos (las líneas «@@repo|clave|estado|nota»).
  function marcarProyectos(mensajes) {
    for (const m of mensajes) {
      if (!m.startsWith("@@repo|")) continue;
      const [, clave, est, dato] = m.split("|");
      const caja = $("estado-" + clave);
      if (!caja) continue;
      vaciar(caja);
      if (est === "analizando") caja.append(el("span", { clase: "rueda pequena", "aria-hidden": "true" }), el("span", { clase: "ayuda" }, " Analizando…"));
      else if (est === "hecho") caja.append(el("span", { clase: "chip" }, "Nota " + dato));
      else caja.append(el("span", { clase: "chip alerta" }, "No se pudo revisar"), el("span", { clase: "ayuda" }, " " + dato));
    }
  }

  function pintarProyectos() {
    const p = vaciar($("p-proyectos"));
    p.append(el("h2", {}, "Mis proyectos"));
    if (!estado.hay_candidatura) return sinCandidatura(p);
    const visor = el("div", { id: "visor-proyecto" });
    const progreso = el("div", {});

    async function revisarUno(r, boton) {
      avisar("");
      marcarProyectos(["@@repo|" + r.clave + "|analizando|"]);
      try {
        const res = await conBoton(boton, progreso, "Revisando " + r.nombre + "…", "/api/repos/revisar", { repo: r.repo });
        await recargar();
        informe($("visor-proyecto"), res.clave);
        avisar(r.nombre + ": nota " + res.nota + ".", "ok");
      } catch (e) { avisar(e.message); marcarProyectos(["@@repo|" + r.clave + "|error|" + e.message]); }
    }

    const todos = el("button", { type: "button", clase: "btn principal" }, estado.repos.length > 1 ? "Revisar todos (" + estado.repos.length + ")" : "Revisar mi proyecto");
    todos.addEventListener("click", async () => {
      avisar("");
      try {
        const r = await conBoton(todos, progreso, "Revisando tus proyectos uno a uno…", "/api/repos/revisar-todos", {}, marcarProyectos);
        await recargar();
        const bien = r.repos.filter((x) => x.nota !== undefined);
        avisar("He revisado " + plural(bien.length, "proyecto", "proyectos") + ": " + bien.map((x) => x.nombre + " " + x.nota).join(", ") + "."
          + (bien.length < r.repos.length ? " Alguno no se pudo revisar: mira su tarjeta." : " Abajo, lo que falla en cada uno."), bien.length ? "ok" : "error");
      } catch (e) { avisar(e.message); }
    });
    p.append(el("p", { clase: "intro" }, "Los proyectos que pondrías delante de quien te evalúa. Elígelos en ", el("a", { href: "#perfil" }, "tu perfil"),
      " (te enseño tus repos de GitHub) o añade aquí la carpeta de uno de tu ordenador."));
    if (estado.repos.length) p.append(el("div", { clase: "fila" }, todos), progreso);

    if (estado.repos.length) {
      p.append(el("ul", { clase: "lista" }, estado.repos.map((r) => tarjetaProyecto(r, progreso, revisarUno))));
    } else {
      p.append(el("div", { clase: "aviso" }, "Todavía no has elegido ningún proyecto. ", el("a", { href: "#perfil" }, "Elígelos en tu perfil"), " o añade una carpeta aquí abajo."));
    }

    const carpeta = el("button", { type: "button", clase: "btn" }, "Elegir carpeta");
    const direccion = el("input", { type: "text", id: "repo-nuevo", placeholder: "https://github.com/tu-usuario/tu-proyecto o C:\\Proyectos\\mi-proyecto", autocomplete: "off" });
    const anadir = el("button", { type: "button", clase: "btn suave" }, "Añadir");
    async function agregar(valor) {
      const a = await protegido(() => api("/api/repos/agregar", { repo: valor }));
      if (!a) return;
      await recargar();
      const nuevo = estado.repos.find((x) => x.repo === a.repo);
      if (nuevo) await revisarUno(nuevo, null);
    }
    carpeta.addEventListener("click", async () => {
      bloquear(carpeta, true);
      const r = await protegido(() => api("/api/repos/carpeta", {}));
      bloquear(carpeta, false);
      if (r && r.ruta) await agregar(r.ruta);
    });
    anadir.addEventListener("click", async () => { if (direccion.value.trim()) { const v = direccion.value; direccion.value = ""; await agregar(v); } });
    direccion.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); anadir.click(); } });
    p.append(el("details", { clase: "tarjeta plegable" }, el("summary", {}, "Añadir otro proyecto"),
      el("div", { clase: "fila" }, carpeta),
      el("div", { clase: "campo" }, el("label", { for: "repo-nuevo" }, "O escribe la dirección o la ruta"), direccion), el("div", { clase: "fila" }, anadir)));
    const locales = estado.repos.filter((r) => !/^https?:\/\//i.test(r.repo));
    if (locales.length) {
      const elegido = el("select", { id: "profundo-repo", "aria-label": "Proyecto para el análisis profundo" }, locales.map((r) => el("option", { value: r.repo }, r.nombre)));
      p.append(el("div", { clase: "campo" }, el("label", { for: "profundo-repo" }, "Proyecto para el análisis profundo con tu IA"), elegido), bloqueProfundo("repo", () => elegido.value));
    }
    p.append(visor);
  }

  // ---------------------------------------------------------------- GitHub
  function pintarGitHub() {
    const p = vaciar($("p-github"));
    p.append(el("h2", {}, "GitHub"));
    if (!estado.hay_candidatura) return sinCandidatura(p);
    const c = estado.candidatura;
    const token = el("input", { type: "password", id: "gh-token", autocomplete: "off", placeholder: c.tiene_token ? "Ya hay un token guardado; escribe otro para cambiarlo" : "Opcional" });
    const quitar = el("input", { type: "checkbox", id: "gh-quitar" });
    const guardar = el("button", { type: "button", clase: "btn" }, "Guardar el token");
    const revisar = el("button", { type: "button", clase: "btn principal", disabled: !c.github }, "Revisar mi GitHub");
    const progreso = el("div", {});
    const visor = el("div", {});
    guardar.addEventListener("click", async () => {
      if (!token.value.trim() && !quitar.checked) { avisar("Escribe un token para guardarlo (o marca la casilla para quitar el que tienes)."); return; }
      const r = await protegido(() => api("/api/github/guardar", { token: token.value, quitar_token: quitar.checked }));
      if (r) { await recargar(); avisar("Guardado.", "ok"); }
    });
    revisar.addEventListener("click", async () => {
      avisar("");
      try {
        if (token.value || quitar.checked) await api("/api/github/guardar", { token: token.value, quitar_token: quitar.checked });
        token.value = "";
        const r = await conBoton(revisar, progreso, "Leyendo tu perfil y tus proyectos en GitHub…", "/api/github/revisar");
        await recargar();
        informe($("visor-github"), "github");
        avisar("Tu perfil de GitHub tiene nota " + r.nota + ".", "ok");
      } catch (e) { avisar(e.message); }
    });
    p.append(el("p", { clase: "intro" }, "Reviso tu perfil como lo ve quien te evalúa: tu README de perfil, tu bio, tus repos fijados y la nota de tus mejores proyectos."),
      el("div", { clase: "tarjeta" },
        c.github
          ? el("p", { clase: "usuario-fijo" }, "Tu usuario: ", fuera("https://github.com/" + encodeURIComponent(c.github), c.github + " ↗"), " · ",
            el("a", { href: "#perfil" }, "Cambiarlo en tu perfil"))
          : el("div", { clase: "aviso" }, "Todavía no me has dicho tu usuario de GitHub. ", el("a", { href: "#perfil" }, "Escríbelo en tu perfil"), " (si no tienes cuenta, ",
            fuera(WEB.githubNuevo, "créala gratis ↗"), ")."),
        campo("Token de GitHub (opcional)", token, "Sin token leo tus repos públicos recientes; con token leo los que tienes fijados y hago más búsquedas sin que GitHub me corte. Créalo sin marcar ningún permiso. Se guarda solo en candidatura.json de este ordenador: nunca aparece en los informes."),
        el("p", { clase: "ayuda" }, fuera(WEB.githubToken, "Crear un token en GitHub ↗")),
        c.tiene_token ? el("label", { clase: "marca-check", for: "gh-quitar" }, quitar, "Quitar el token guardado") : null,
        c.tiene_token && c.carpeta_en_git ? el("div", { clase: "aviso" }, "Tu carpeta de candidatura está dentro de un repositorio git. candidatura.json lleva tu token: ya está en su .gitignore, pero no la subas ni la compartas.") : null,
        el("div", { clase: "fila" }, revisar, guardar)), progreso);
    visor.id = "visor-github";
    p.append(visor);
    if (estado.informes.github) informe(visor, "github");
  }

  // ---------------------------------------------------------------- Empresas
  function pintarEmpresasEncontradas() {
    const caja = $("empresas-encontradas");
    if (!caja) return;
    vaciar(caja);
    if (!busqueda || !busqueda.busqueda) {
      caja.append(el("p", { clase: "ayuda" }, "Todavía no has buscado ofertas. Pulsa «Buscar empresas que contratan junior»: uso la misma búsqueda que en Ofertas."));
      return;
    }
    const b = busqueda.busqueda;
    const porId = Object.fromEntries(b.ofertas.map((o) => [o.id, o]));
    if (!b.empresas.length) {
      caja.append(el("p", { clase: "ayuda" }, "En la última búsqueda no hay empresas con ofertas para junior. Prueba con más ciudades, «Remoto» u otras tecnologías."));
      return;
    }
    caja.append(el("p", { clase: "ayuda" }, plural(b.empresas.length, "empresa busca", "empresas buscan") + " junior según tu búsqueda del " + String(b.fecha).slice(0, 10) + ". Las primeras tienen más ofertas y mejor nota."));
    caja.append(el("ul", { clase: "lista empresas" }, b.empresas.map((e) => {
      const ofertas = e.ofertas.map((id) => porId[id]).filter(Boolean);
      const datos = [e.ubicaciones.slice(0, 3).join(", "), e.modalidades.map((m) => TEXTO_MODALIDAD[m]).filter((m) => m && !e.ubicaciones.some((u) => normal(u).includes(normal(m)))).join("/"),
        e.salario_max ? "hasta " + e.salario_max.toLocaleString("es-ES") + " €/año" : ""].filter(Boolean).join(" · ");
      return el("li", {},
        el("div", { clase: "oferta-cabeza" }, el("span", { clase: "puntos" }, String(e.mejor)),
          el("div", {}, el("p", { clase: "nombre" }, e.empresa), el("p", { clase: "empresa" }, plural(ofertas.length, "oferta junior", "ofertas junior") + (datos ? " · " + datos : "")))),
        el("div", { clase: "chips" }, e.tecnologias.slice(0, 8).map((t) => el("span", { clase: estado.candidatura.stack.includes(t) ? "chip tuya" : "chip claro" }, t)), chipCandidatura(e.candidatura)),
        el("details", { clase: "resumen" }, el("summary", {}, "Ver sus ofertas"),
          el("ul", { clase: "simple" }, ofertas.map((o) => el("li", {}, fuera(o.url, o.titulo + " ↗"), " · " + TEXTO_CUBO[o.cubo] + " (" + o.puntuacion + ")",
            o.candidatura ? " · " + o.candidatura.estado_texto : "")))),
        el("div", { clase: "acciones" }, botonesCandidatura(e.candidatura, "/api/empresas/candidatura", { empresa: e.empresa }, e.empresa),
          el("a", { clase: "btn suave", href: "#ofertas" }, "Ir a sus ofertas")));
    })));
  }

  function bloqueRadarGitHub() {
    const c = estado.candidatura;
    const ciudad = el("input", { type: "text", id: "em-ciudad", valor: c.ciudades.filter((x) => normal(x) !== "remoto").join(", "), autocomplete: "off" });
    const por_defecto = c.stack.map((s) => s.toLowerCase()).filter((s) => LENGUAJES_GITHUB.includes(s));
    const lenguajes = el("input", { type: "text", id: "em-lenguajes", valor: por_defecto.join(", "), autocomplete: "off" });
    const buscar = el("button", { type: "button", clase: "btn" }, "Buscar en GitHub");
    const progreso = el("div", {});
    const visor = el("div", { id: "visor-empresas" });
    const descargas = el("div", { clase: "fila" });
    if (estado.informes.csv) descargas.append(el("a", { clase: "btn suave", href: "/descargar/empresas.csv?t=" + encodeURIComponent(TOKEN), download: "empresas.csv" }, "Descargar el CSV"));
    if (estado.informes.empresas) {
      descargas.append(el("button", { type: "button", clase: "btn suave", onclick: async () => {
        const r = await protegido(() => api("/api/empresas/a-candidaturas", {}));
        if (!r) return;
        await recargar();
        avisar("He añadido " + plural(r["añadidas"], "empresa", "empresas") + " a tus candidaturas como «por enviar»" + (r.repetidas ? " (" + r.repetidas + " ya las tenías)" : "") + ".", "ok");
      } }, "Añadir todas a mis candidaturas"));
    }
    buscar.addEventListener("click", async () => {
      avisar("");
      try {
        const r = await conBoton(buscar, progreso, "Buscando empresas en GitHub…", "/api/empresas/buscar",
          { ciudad: ciudad.value, lenguajes: lenguajes.value.split(/[,;]/).map((x) => x.trim()).filter(Boolean) });
        await recargar();
        informe($("visor-empresas"), "empresas");
        avisar("He encontrado " + r.empresas + " empresas.", "ok");
      } catch (e) { avisar(e.message); }
    });
    const caja = el("details", { clase: "tarjeta plegable" }, el("summary", {}, "Buscar también en GitHub (empresas con equipo técnico, aunque no tengan ofertas)"),
      el("p", { clase: "ayuda" }, "Busco empresas a partir de perfiles públicos de GitHub de tu ciudad: sirven para candidaturas espontáneas. Son pistas para investigar, no un censo. Tarda unos minutos: GitHub solo deja 30 consultas por minuto."),
      el("div", { clase: "rejilla" }, campo("Ciudad", ciudad, "Tal como la escribe la gente. Varias variantes, separadas por comas: valencia, valència."),
        campo("Lenguajes", lenguajes, "De GitHub: java, typescript, python…")),
      c.tiene_token ? null : el("p", { clase: "ayuda" }, "Necesito un token de GitHub: pégalo en la pantalla ", el("a", { href: "#github" }, "GitHub"), "."),
      el("div", { clase: "fila" }, buscar), progreso, descargas, visor);
    if (estado.informes.empresas) caja.addEventListener("toggle", () => { if (caja.open && !visor.firstChild) informe(visor, "empresas"); });
    return caja;
  }

  function pintarEmpresas() {
    const p = vaciar($("p-empresas"));
    p.append(el("h2", {}, "Empresas"));
    if (!estado.hay_candidatura) return sinCandidatura(p);
    const buscar = el("button", { type: "button", clase: "btn principal" }, busqueda && busqueda.busqueda ? "Actualizar la búsqueda" : "Buscar empresas que contratan junior");
    const progreso = el("div", {});
    buscar.addEventListener("click", async () => {
      avisar("");
      try {
        const r = await conBoton(buscar, progreso, "Buscando ofertas junior para ver qué empresas contratan…", "/api/busqueda/buscar", {});
        await recargar();
        avisar(r.resumen + (r.errores.length ? " " + r.errores.join(" ") : ""), "ok");
      } catch (e) { avisar(e.message); }
    });
    p.append(el("p", { clase: "intro" }, "Las empresas que ahora mismo buscan junior con tu stack y en tus ciudades, sacadas de las ofertas. Apúntalas o marca que ya te has presentado: van directas a tus candidaturas."),
      el("div", { clase: "fila" }, buscar, el("a", { clase: "btn suave", href: "#perfil" }, "Cambiar tecnologías y ciudades")), progreso,
      el("div", { id: "empresas-encontradas" }), bloqueRadarGitHub());
    pintarEmpresasEncontradas();
  }

  // ---------------------------------------------------------------- Plantillas
  const SECCIONES_PLANTILLA = [
    ["pdf", "CV en PDF", "Para ver cómo queda un CV que pasa el filtro y enviarlo tal cual después de cambiar tus datos (con un editor de PDF) o copiarlo a mano."],
    ["word", "CV en Word", "Para editar: ábrelas con Word, LibreOffice o Google Docs, cambia los corchetes y guárdalas como PDF con tu nombre."],
    ["texto", "Textos para copiar", "Mensajes, LinkedIn y la carta de presentación. Míralos aquí, o guarda una copia y ábrela con el Bloc de notas o cualquier editor."],
  ];

  // «Guardar copia» descarga el archivo; en las plantillas de texto, «Ver el texto» lo enseña aquí mismo. Nada se abre en el ordenador por sorpresa.
  function tarjetaPlantilla(t) {
    const vista = el("div", { clase: "vista-plantilla oculto" });
    const ver = t.seccion !== "texto" ? null : el("button", { type: "button", clase: "btn suave", "aria-expanded": "false", onclick: async (e) => {
      const b = e.currentTarget;
      if (b.getAttribute("aria-expanded") === "true") {
        vista.classList.add("oculto"); b.setAttribute("aria-expanded", "false"); b.textContent = "Ver el texto";
        return;
      }
      if (!vista.firstChild) {
        const r = await protegido(() => api("/api/plantillas/vista?nombre=" + encodeURIComponent(t.nombre)));
        if (!r) return;
        vista.append(el("div", { clase: "texto-copiable", tabindex: "0", role: "region", "aria-label": "Texto de " + t.titulo }, textoConHuecos(r.texto)));
      }
      vista.classList.remove("oculto"); b.setAttribute("aria-expanded", "true"); b.textContent = "Ocultar el texto";
    } }, "Ver el texto");
    return el("li", { clase: "plantilla" },
      el("p", { clase: "nombre" }, t.titulo), el("span", { clase: "chip" }, t.tipo), t.descripcion ? el("p", { clase: "ayuda" }, t.descripcion) : null,
      el("p", { clase: "ruta" }, t.nombre),
      el("div", { clase: "acciones" },
        el("a", { clase: "btn", href: "/plantillas/" + encodeURIComponent(t.nombre) + "?t=" + encodeURIComponent(TOKEN), download: t.nombre }, "Guardar copia"), ver),
      vista);
  }

  function pintarPlantillas() {
    const p = vaciar($("p-plantillas"));
    p.append(el("h2", {}, "Plantillas"), el("p", { clase: "intro" }, "Plantillas de CV que pasan el filtro de los sistemas de selección, y textos para LinkedIn y tus mensajes. Cada CV está pensado para una formación: elige el tuyo, cambia lo que va entre corchetes y guárdalo como Nombre-Apellido-CV.pdf."));
    if (!estado.plantillas.length) {
      p.append(el("div", { clase: "aviso" }, "No encuentro la carpeta plantillas junto al programa. Si la has movido, vuelve a descomprimir el zip."));
      return;
    }
    for (const [id, titulo, ayuda] of SECCIONES_PLANTILLA) {
      const suyas = estado.plantillas.filter((t) => t.seccion === id);
      if (!suyas.length) continue;
      p.append(el("section", { clase: "seccion-plantillas", "aria-label": titulo }, el("h3", {}, titulo), el("p", { clase: "ayuda" }, ayuda),
        el("ul", { clase: "rejilla-plantillas" }, suyas.map((t) => tarjetaPlantilla(t)))));
    }
  }

  // ---------------------------------------------------------------- Copiar y textos con huecos
  // Copiar al portapapeles sin ninguna librería: la API del navegador y, si no está, un cuadro de texto temporal.
  async function copiar(texto, boton) {
    let hecho = false;
    try { await navigator.clipboard.writeText(texto); hecho = true; } catch (e) { /* se prueba el otro camino */ }
    if (!hecho) {
      const caja = el("textarea", { "aria-hidden": "true", tabindex: "-1" });
      caja.value = texto;
      caja.style.position = "fixed";
      caja.style.opacity = "0";
      document.body.append(caja);
      caja.select();
      try { hecho = document.execCommand("copy"); } catch (e) { hecho = false; }
      caja.remove();
    }
    if (boton) {
      const antes = boton.textContent;
      boton.textContent = hecho ? "Copiado" : "No he podido copiar: selecciónalo a mano";
      setTimeout(() => { boton.textContent = antes; }, 2000);
    }
    return hecho;
  }

  // El texto con lo que falta por completar entre corchetes, resaltado.
  function textoConHuecos(texto) {
    return String(texto).split(/(\[[^\[\]]+\])/).map((parte) => (/^\[[^\[\]]+\]$/.test(parte) ? el("mark", {}, parte) : parte));
  }

  function bloqueCopiable(texto, titulo, donde, nota) {
    const boton = el("button", { type: "button", clase: "btn suave" }, "Copiar");
    boton.addEventListener("click", () => copiar(texto, boton));
    return el("div", { clase: "propuesta" }, el("h3", {}, titulo), donde ? el("p", { clase: "donde" }, donde) : null,
      nota ? el("p", { clase: "ayuda" }, nota) : null,
      el("div", { clase: "texto-copiable" }, textoConHuecos(texto)), el("div", { clase: "fila" }, boton));
  }

  // ---------------------------------------------------------------- LinkedIn
  async function subirLinkedIn(archivo, progreso, botones) {
    if (!archivo) return;
    avisar("");
    botones.forEach((b) => bloquear(b, true));
    try {
      const r = await api("/api/linkedin/subir", undefined, { post: true, crudo: archivo });
      avisar((r.origen === "pdf" ? "He leído el PDF de tu perfil" : "He leído " + r.archivos.length + " archivos del export") + ". Revisando tu perfil…", "ok");
      const rev = await correr("/api/linkedin/revisar", {}, progreso, "Revisando tu LinkedIn…");
      await recargar();
      avisar("Tu perfil de LinkedIn tiene nota " + rev.nota + "." + (r.origen === "pdf" ? " Cuando te llegue el archivo de LinkedIn, súbelo: trae tus aptitudes y proyectos." : ""), "ok");
    } catch (e) { avisar(e.message); }
    finally { botones.forEach((b) => bloquear(b, false)); }
  }

  const GRUPOS_LINKEDIN = [["Titular: elige uno", ["titular"]], ["Acerca de", ["acerca-de"]], ["Aptitudes", ["aptitudes"]],
    ["Proyectos: uno por repo", ["proyecto"]], ["Experiencia", ["puesto"]], ["Enlaces", ["sitio-web"]],
    ["Publicaciones: ideas con borrador, sobre lo que has hecho", ["publicacion"]]];

  function tablaPalabrasClave(filas, total) {
    const faltan = filas.filter((f) => !f.en_linkedin && f.repos.length);
    return el("div", { clase: "tarjeta palabras-clave" },
      el("h3", {}, "Lo que buscan los reclutadores (según tus " + total + " ofertas)"),
      el("p", { clase: "ayuda" }, faltan.length
        ? "Demuestras " + faltan.map((f) => f.tecnologia).join(", ") + " en tus repos pero tu LinkedIn no lo nombra: quien busque esas palabras no te encuentra."
        : "Tu LinkedIn nombra lo que más piden tus ofertas y demuestras en tus repos."),
      el("table", {}, el("thead", {}, el("tr", {}, ["Tecnología", "Ofertas", "En LinkedIn", "En tu CV", "En tus repos"].map((t) => el("th", {}, t)))),
        el("tbody", {}, filas.map((f) => el("tr", { clase: !f.en_linkedin && f.repos.length ? "falta" : "" },
          el("td", {}, f.tecnologia), el("td", {}, String(f.ofertas)), el("td", {}, f.en_linkedin ? "Sí" : "No"),
          el("td", {}, f.en_cv === null ? "—" : f.en_cv ? "Sí" : "No"), el("td", {}, f.repos.length ? f.repos.join(", ") : "No"))))));
  }

  async function resultadoLinkedIn(contenedor) {
    vaciar(contenedor);
    let r;
    try { r = await api("/api/linkedin"); } catch (e) { return; }
    if (!r.informe) return;
    const clase = r.nota >= 75 ? "sube" : r.nota < 50 ? "baja" : "";
    contenedor.append(el("div", { clase: "tarjeta" }, el("div", { clase: "nota-grande" }, anilloNota(r.nota),
      el("div", {}, el("p", { clase: "letra" }, (r.letra ? r.letra + " · " : "") + r.etiqueta), el("p", { clase: "ayuda " + clase }, r.resumen)))));
    if (r.del_pdf) contenedor.append(el("div", { clase: "aviso" }, el("b", {}, "Revisado con el PDF de tu perfil"),
      "El PDF no trae tus aptitudes ni tus proyectos: esas comprobaciones no cuentan todavía. Cuando LinkedIn te envíe el archivo de tus datos, súbelo aquí y tendrás la nota completa."));
    else if (r.faltan && r.faltan.length) contenedor.append(el("p", { clase: "ayuda" }, "El export no trae: " + r.faltan.join(", ") + ". Esas comprobaciones no cuentan."));
    if (r.palabras_clave && r.palabras_clave.length) contenedor.append(tablaPalabrasClave(r.palabras_clave, r.total_ofertas));
    else contenedor.append(el("p", { clase: "ayuda" }, "Busca ofertas en ", el("a", { href: "#ofertas" }, "Ofertas"),
      " y vuelve a revisar: te diré qué palabras buscan los reclutadores para tu perfil y cuáles no aparecen en tu LinkedIn."));
    contenedor.append(el("p", { clase: "ayuda" }, "Los textos salen de tus repos (qué hacen, sus tests, sus endpoints y cómo están hechos) y de tus ofertas. " +
      "Lo que está entre corchetes no lo puedo saber yo: escríbelo tú."));
    const propuestas = r.propuestas || [];
    for (const [titulo, ids] of GRUPOS_LINKEDIN) {
      const del_grupo = propuestas.filter((x) => ids.some((id) => x.id === id || x.id.startsWith(id + "-")));
      if (!del_grupo.length) continue;
      contenedor.append(el("h3", {}, titulo));
      for (const x of del_grupo) contenedor.append(bloqueCopiable(x.texto, x.titulo, x.donde, x.nota));
    }
    if (r.manual && r.manual.length) {
      contenedor.append(el("h3", {}, "Lo que el export no trae: revísalo tú"), el("p", { clase: "ayuda" }, "No cuenta para la nota."),
        el("ul", { clase: "simple" }, r.manual.map((t) => el("li", {}, t))));
    }
    const marco = el("div", {});
    contenedor.append(el("details", {}, el("summary", {}, "Ver el informe completo"), marco));
    contenedor.querySelector("details").addEventListener("toggle", (ev) => { if (ev.currentTarget.open) informe(marco, "linkedin"); });
    contenedor.append(el("div", { clase: "fila" }, el("button", { type: "button", clase: "btn suave", onclick: async () => {
      if (await protegido(() => api("/api/linkedin/borrar", {}))) { await recargar(); avisar("He borrado tus datos de LinkedIn de este ordenador.", "ok"); }
    } }, "Borrar mis datos de LinkedIn")));
  }

  function pintarLinkedIn() {
    const p = vaciar($("p-linkedin"));
    p.append(el("h2", {}, "LinkedIn"));
    if (!estado.hay_candidatura) return sinCandidatura(p);
    const progreso = el("div", {});
    const visor = el("div", { id: "visor-linkedin" });
    const selector = el("input", { type: "file", id: "archivo-linkedin", "aria-label": "Elegir el archivo de tu LinkedIn", accept: ".zip,.pdf", clase: "visualmente-oculto", tabindex: "-1" });
    const li = estado.linkedin || {};
    const elegir = el("button", { type: "button", clase: "btn principal" }, li.hay_export ? "Subir otro archivo" : "Elegir el archivo (.zip o .pdf)");
    elegir.addEventListener("click", () => selector.click());
    selector.addEventListener("change", () => {
      const archivo = selector.files[0];
      subirLinkedIn(archivo, progreso, [elegir]).finally(() => { selector.value = ""; });
    });
    const zona = zonaDeArrastre(elegir, "o suelta aquí el .zip que te envía LinkedIn o el PDF de tu perfil", (f) => subirLinkedIn(f, progreso, [elegir]));
    p.append(el("p", { clase: "intro" }, "Reviso tu perfil de LinkedIn: titular, «Acerca de», aptitudes, proyectos, enlaces, ubicación y formación. Te digo qué arreglar primero y te propongo los textos."),
      el("div", { clase: "rejilla dos-opciones" },
        el("div", { clase: "opcion" }, el("p", { clase: "antetitulo" }, "Ahora mismo · 1 minuto"), el("h3", {}, "El PDF de tu perfil"),
          el("ol", { clase: "simple numerada" }, el("li", {}, "Abre ", fuera(WEB.linkedinPerfil, "tu perfil de LinkedIn ↗"), "."),
            el("li", {}, "Pulsa «Más» (o «Recursos») y luego «Guardar en PDF»."), el("li", {}, "Sube aquí ese PDF.")),
          el("p", { clase: "ayuda" }, "Trae titular, «Acerca de», experiencia y formación. No trae todas tus aptitudes ni tus proyectos.")),
        el("div", { clase: "opcion" }, el("p", { clase: "antetitulo" }, "Completo · de 10 minutos a 24 horas"), el("h3", {}, "El archivo de tus datos"),
          el("ol", { clase: "simple numerada" }, el("li", {}, "Abre ", fuera(WEB.linkedinDatos, "Descargar mis datos en LinkedIn ↗"), "."),
            el("li", {}, "Marca la primera opción, la descarga rápida (no «el archivo más grande»), y pulsa «Solicitar archivo»."),
            el("li", {}, "Cuando te llegue el correo, descarga el .zip y súbelo aquí.")),
          el("p", { clase: "ayuda" }, "La rápida llega en unos 10 minutos. Si pediste el archivo grande, LinkedIn tarda hasta 24 horas: mientras, usa el PDF."))),
      el("p", { clase: "ayuda" }, "Privacidad: del zip solo guardo siete archivos (perfil, puestos, formación, aptitudes, proyectos, certificaciones e idiomas) en tu carpeta mi-candidatura. Tus conexiones y tus mensajes no se abren ni se guardan, y el zip no se conserva."),
      zona, selector, progreso, visor);
    if (li.informe) resultadoLinkedIn(visor);
    if (li.hay_export) p.append(bloqueProfundo("linkedin"));
  }

  // ---------------------------------------------------------------- Análisis profundo con tu IA
  // Dos pasos sin red: el panel prepara un texto anonimizado para copiarlo en el chat que uses, y lee la respuesta que pegues. Todo con textContent:
  // la respuesta de la IA es texto no fiable y nunca se interpreta como HTML. No cambia la nota.
  function bloqueProfundo(tipo, repo) {
    const caja = el("details", { clase: "tarjeta plegable" }, el("summary", {}, "Análisis profundo con tu IA"));
    const salida = el("div", {});
    const prompt = el("textarea", { id: "profundo-prompt-" + tipo, readonly: true, rows: "6", "aria-label": "Texto para copiar en tu IA" });
    const quitado = el("p", { clase: "ayuda" });
    const copia = el("div", { clase: "campo", hidden: true }, el("label", { for: "profundo-prompt-" + tipo }, "Paso 1 · Copia este texto en tu IA"), prompt, quitado);
    const preparar = el("button", { type: "button", clase: "btn suave" }, "Preparar el texto");
    const botonCopiar = el("button", { type: "button", clase: "btn suave" }, "Copiar");
    botonCopiar.addEventListener("click", () => copiar(prompt.value, botonCopiar));
    copia.append(botonCopiar);
    preparar.addEventListener("click", async () => {
      avisar("");
      bloquear(preparar, true);
      const r = await protegido(() => api("/api/profundo/prompt", { tipo, repo: repo ? repo() : "" }));
      bloquear(preparar, false);
      if (!r) return;
      prompt.value = r.prompt;
      quitado.textContent = (r.quitados.length ? "He quitado de tus datos: " + r.quitados.join(", ") + ". " : "No había datos personales que quitar. ")
        + (r.recortado ? "Tu material era largo y lo he acortado. " : "") + "Este programa no envía nada: el texto solo sale cuando tú lo pegas.";
      copia.hidden = false;
    });
    const respuesta = el("textarea", { id: "profundo-respuesta-" + tipo, rows: "6", placeholder: "Pega aquí el bloque JSON que te devuelva tu IA", autocomplete: "off" });
    const leer = el("button", { type: "button", clase: "btn suave" }, "Leer la respuesta");
    leer.addEventListener("click", async () => {
      avisar("");
      vaciar(salida);
      bloquear(leer, true);
      const r = await protegido(() => api("/api/profundo/respuesta", { tipo, texto: respuesta.value }));
      bloquear(leer, false);
      if (r) salida.append(opinionDeLaIA(r));
    });
    caja.append(el("p", { clase: "ayuda" }, "Para una segunda opinión: copia el texto en el chat de IA que prefieras, pega aquí su respuesta y la leo. Tu nombre, correo, teléfono y demás datos personales se quitan antes."),
      el("div", { clase: "fila" }, preparar), copia,
      el("div", { clase: "campo" }, el("label", { for: "profundo-respuesta-" + tipo }, "Paso 2 · Pega aquí la respuesta"), respuesta), el("div", { clase: "fila" }, leer), salida);
    return caja;
  }

  function opinionDeLaIA(r) {
    const o = r.opinion;
    const lista = (titulo, items) => items.length ? [el("h4", {}, titulo), el("ul", { clase: "simple" }, items)] : [];
    return el("div", { clase: "tarjeta" }, el("h3", {}, r.titulo), el("p", { clase: "ayuda" }, r.aviso),
      lista("Puntos fuertes", o.puntos_fuertes.map((x) => el("li", {}, x))),
      lista("Mejoras", o.mejoras.map((m) => el("li", {}, el("b", {}, m.donde + ": "), m.problema, " → ", m.propuesta))),
      lista("Reescrituras", o.reescrituras.map((x) => el("li", {}, "Antes: " + x.original + " — Después: " + x.nueva))));
  }

  // ---------------------------------------------------------------- Candidaturas
  function accionDeSemana(a, mostrarMensaje, marcarHecha) {
    return el("div", { clase: "accion" + (a.vencida ? " vencida" : "") },
      el("h4", {}, a.accion + " · " + a.empresa + (a.puesto ? " (" + a.puesto + ")" : "")),
      el("p", {}, a.explicacion),
      (a.radiografia || []).map((s) => el("p", { clase: "ayuda" }, s.titulo + ": pregunta «" + s.pregunta + "»")),
      a.mensajes.length ? el("div", { clase: "fila" }, a.mensajes.map((m) =>
        el("button", { type: "button", clase: "btn suave", onclick: () => mostrarMensaje(a.fila, m.numero) }, m.titulo))) : null,
      el("div", { clase: "fila" }, el("button", { type: "button", clase: "btn suave", onclick: (e) => marcarHecha(a, e.currentTarget) }, a.boton)));
  }

  async function cargarCandidaturas(contenedor) {
    vaciar(contenedor);
    let r;
    try { r = await api("/api/candidaturas"); } catch (e) { avisar(e.message); return; }
    const caja = el("div", { id: "caja-mensaje" });
    const mostrarMensaje = async (numero, mensaje) => {
      const m = await protegido(() => api("/api/candidaturas/mensaje", { numero, mensaje }));
      vaciar(caja);
      if (!m) return;
      caja.append(el("h3", {}, "Mensaje para " + m.empresa), ...m.mensajes.map((x) => bloqueCopiable(x.texto, x.numero + ". " + x.titulo,
        x.pendientes.length ? "Completa lo que está resaltado entre corchetes: " + x.pendientes.join(", ") : "Listo para copiar.")));
      caja.scrollIntoView({ block: "nearest" });
    };
    const marcarHecha = async (a, boton) => {
      bloquear(boton, true);
      const h = await protegido(() => api("/api/candidaturas/hecha", { numero: a.fila, regla: a.regla }));
      bloquear(boton, false);
      if (h) { await recargar(); avisar(a.empresa + ": hecho" + (a.pasa_a ? " (" + h.estado_texto + ")" : "") + ".", "ok"); }
    };
    contenedor.append(el("p", { clase: "intro" }, r.resumen));
    for (const a of r.avisos || []) contenedor.append(el("div", { clase: "aviso" }, a));
    contenedor.append(el("h3", {}, "Esta semana"));
    if (r.esta_semana.length) {
      const TOPE = 5;      // con muchas acciones no abruma: las primeras a la vista y las demás plegadas
      r.esta_semana.slice(0, TOPE).forEach((a) => contenedor.append(accionDeSemana(a, mostrarMensaje, marcarHecha)));
      if (r.esta_semana.length > TOPE) {
        const resto = el("details", {}, el("summary", {}, "Ver las " + (r.esta_semana.length - TOPE) + " restantes"));
        r.esta_semana.slice(TOPE).forEach((a) => resto.append(accionDeSemana(a, mostrarMensaje, marcarHecha)));
        contenedor.append(resto);
      }
    }
    else contenedor.append(el("p", { clase: "ayuda" }, "Esta semana no te toca nada. Buen momento para enviar nuevas candidaturas."));
    contenedor.append(caja);

    contenedor.append(el("h3", {}, "Tus candidaturas (" + r.candidaturas.length + ")"));
    if (!r.candidaturas.length) contenedor.append(el("p", { clase: "ayuda" }, "Todavía no has apuntado ninguna. Busca en ", el("a", { href: "#ofertas" }, "Ofertas"),
      " o en ", el("a", { href: "#empresas" }, "Empresas"), " y pulsa «Ya me he presentado»: se apuntan solas. También puedes apuntarla a mano abajo."));
    else {
      contenedor.append(el("ul", { clase: "lista" }, r.candidaturas.map((c) => {
        const cambio = el("select", { "aria-label": "Estado de " + c.empresa }, Object.entries(r.estados).map(([id, texto]) => el("option", { value: id, selected: id === c.estado }, texto)));
        if (!r.estados[c.estado]) cambio.prepend(el("option", { value: "", selected: true }, c.estado_texto));
        cambio.addEventListener("change", async () => {
          if (!cambio.value) return;
          if (await protegido(() => api("/api/candidaturas/estado", { numero: c.numero, estado: cambio.value }))) { await recargar(); avisar(c.empresa + ": " + r.estados[cambio.value] + ".", "ok"); }
        });
        return el("li", {}, el("span", { clase: "nombre" }, c.numero + ". " + c.empresa), c.puesto ? el("span", { clase: "chip" }, c.puesto) : null,
          c.canal ? el("span", { clase: "chip claro" }, c.canal) : null,
          c.idioma === "en" ? el("span", { clase: "chip claro" }, "en inglés") : null,
          el("span", { clase: "chip estado-" + c.estado }, "Estado: " + c.estado_texto),
          el("span", { clase: "chip" }, "desde " + ((c.actualizado || c.fecha || "").slice(0, 10) || "—")),
          el("div", { clase: "fila-estado" }, cambio, el("button", { type: "button", clase: "btn suave", title: "Te enseña el texto ya rellenado del siguiente mensaje para esta candidatura", onclick: () => mostrarMensaje(c.numero, null) }, "Ver el mensaje que toca"),
            c.enlace && /^https?:\/\//i.test(c.enlace) ? fuera(c.enlace, "Abrir la oferta ↗", "btn suave") : null));
      })));
    }
    const emb = r.embudo;
    contenedor.append(el("h3", {}, "Tu embudo"), el("ul", { clase: "simple" }, Object.entries(emb.recuento).filter(([, n]) => n).map(([id, n]) => el("li", {}, (r.estados[id] || "Otros") + ": " + n))));
    if (emb.tasas) {
      contenedor.append(el("p", {}, "Han respondido " + emb.respuestas + " de " + emb.enviadas + " candidaturas enviadas (" + emb.tasas.global + " %)."),
        el("ul", { clase: "simple" }, emb.tasas.por_canal.map((c) => el("li", {}, c.nombre + ": " + c.respuestas + " de " + c.enviadas + " (" + c.tasa + " %)"))));
      if (emb.tasas.por_proyecto.length) contenedor.append(el("p", { clase: "ayuda" }, "Por proyecto destacado:"),
        el("ul", { clase: "simple" }, emb.tasas.por_proyecto.map((c) => el("li", {}, c.nombre + ": " + c.respuestas + " de " + c.enviadas + " (" + c.tasa + " %)"))));
    } else contenedor.append(el("p", { clase: "ayuda" }, emb.frase));
    if (r.diagnostico && r.diagnostico.length) {
      contenedor.append(el("h3", {}, "¿Por qué no me responden?"),
        ...r.diagnostico.map((d) => el("div", { clase: "accion" }, el("h4", {}, d.titulo), el("p", {}, d.texto))));
    }
    return r;
  }

  function pintarCandidaturas() {
    const p = vaciar($("p-candidaturas"));
    p.append(el("h2", {}, "Candidaturas"));
    if (!estado.hay_candidatura) return sinCandidatura(p);
    const empresa = el("input", { type: "text", id: "ca-empresa", autocomplete: "off", required: true });
    const puesto = el("input", { type: "text", id: "ca-puesto", autocomplete: "off" });
    const canal = el("input", { type: "text", id: "ca-canal", autocomplete: "off", list: "canales" });
    const contacto = el("input", { type: "text", id: "ca-contacto", autocomplete: "off" });
    const enlace = el("input", { type: "text", id: "ca-enlace", autocomplete: "off" });
    const proyecto = el("input", { type: "text", id: "ca-proyecto", autocomplete: "off" });
    const estadoInicial = el("select", { id: "ca-estado" }, [["por-enviar", "Por enviar"], ["enviada", "Ya enviada"]].map(([id, t]) => el("option", { value: id }, t)));
    const idioma = el("select", { id: "ca-idioma" }, [["", "Español"], ["en", "Inglés"]].map(([id, t]) => el("option", { value: id }, t)));
    const anadir = el("button", { type: "submit", clase: "btn principal" }, "Añadir candidatura");
    const lista = el("div", { id: "lista-candidaturas" });
    const form = el("form", { novalidate: true },
      el("div", { clase: "rejilla" }, campo("Empresa", empresa), campo("Puesto", puesto)),
      el("div", { clase: "rejilla" }, campo("Canal", canal, "Por dónde te presentas: LinkedIn, portal de empleo, correo, espontánea…"), campo("Persona de contacto", contacto, "Para rellenar los mensajes.")),
      el("div", { clase: "rejilla" }, campo("Enlace a la oferta", enlace), campo("Proyecto que destacas", proyecto, "Opcional: con 10 candidaturas verás cuál te responde más.")),
      el("div", { clase: "rejilla" }, campo("Estado", estadoInicial), campo("Idioma de los mensajes", idioma, "Si la oferta es en inglés, te doy los mensajes en inglés.")),
      el("datalist", { id: "canales" }, ["espontánea", "LinkedIn", "portal de empleo", "correo", "web de la empresa", "recomendación", "GitHub"].map((x) => el("option", { value: x }))),
      el("div", { clase: "fila" }, anadir));
    form.addEventListener("submit", async (ev) => {
      ev.preventDefault();
      bloquear(anadir, true);
      const r = await protegido(() => api("/api/candidaturas/anadir", { empresa: empresa.value, puesto: puesto.value, canal: canal.value, contacto: contacto.value,
        enlace: enlace.value, proyecto: proyecto.value, estado: estadoInicial.value, idioma: idioma.value }));
      bloquear(anadir, false);
      if (r) { await recargar(); avisar("Candidatura " + r.numero + " apuntada.", "ok"); }
    });
    p.append(el("p", { clase: "intro" }, "Aquí llevas tus candidaturas: lo que has enviado, cómo van y lo que toca esta semana, con el mensaje de cada momento ya preparado. Las que marcas en Ofertas y Empresas se apuntan solas. Se guardan en candidaturas.csv, que también puedes abrir con Excel."),
      lista, el("details", { clase: "tarjeta plegable" }, el("summary", {}, "Apuntar una candidatura a mano"), form));
    cargarCandidaturas(lista);
  }

  // ---------------------------------------------------------------- Glosario («Estoy empezando»)
  // Las palabras técnicas se explican la primera vez que salen en cada pantalla: un botón con la palabra que despliega su definición.
  const NO_EXPLICAR = "a,button,input,select,textarea,option,h1,h2,h3,h4,code,pre,mark,summary,label,.termino,.definicion,.texto-copiable,.chip,"
    + ".visualmente-oculto,.cabecera,iframe,script,style,[contenteditable]";
  let glosarioCompilado = null;

  function terminosDelGlosario() {
    if (glosarioCompilado) return glosarioCompilado;
    glosarioCompilado = ((estado && estado.glosario) || []).map((t) => {
      try { return Object.assign({}, t, { rx: new RegExp(t.patron, (t.flags || "").includes("i") ? "i" : "") }); } catch (e) { return null; }
    }).filter(Boolean);
    return glosarioCompilado;
  }

  let numeroDefinicion = 0;

  // La definición va al final del párrafo (o del elemento) donde sale la palabra, no en medio de la frase.
  function alternarDefinicion(boton, definicion) {
    if (boton.definicion && boton.definicion.isConnected) {
      boton.definicion.remove();
      boton.definicion = null;
      boton.setAttribute("aria-expanded", "false");
      boton.removeAttribute("aria-describedby");
      return;
    }
    const id = "definicion-" + (++numeroDefinicion);
    boton.definicion = el("span", { clase: "definicion", role: "note", id }, definicion);
    (boton.closest("p,li,dd,td,div") || boton.parentElement).append(boton.definicion);
    boton.setAttribute("aria-expanded", "true");
    boton.setAttribute("aria-describedby", id);
  }

  function botonDeTermino(t, texto) {
    const boton = el("button", { type: "button", clase: "termino", "aria-expanded": "false", "data-termino": t.nombre }, texto);
    boton.addEventListener("click", () => alternarDefinicion(boton, t.definicion));
    boton.addEventListener("keydown", (ev) => { if (ev.key === "Escape" && boton.definicion) alternarDefinicion(boton, t.definicion); });
    return boton;
  }

  function aplicarGlosario(raiz) {
    if (!raiz || !estado || !estado.hay_candidatura || !estado.candidatura.novato) return;
    const usados = new Set(Array.from(raiz.querySelectorAll(".termino")).map((b) => b.dataset.termino));
    let pendientes = terminosDelGlosario().filter((t) => !usados.has(t.nombre));
    if (!pendientes.length) return;
    const nodos = [];
    const caminante = document.createTreeWalker(raiz, NodeFilter.SHOW_TEXT, {
      acceptNode: (n) => (n.nodeValue.trim() && !(n.parentElement && n.parentElement.closest(NO_EXPLICAR))) ? NodeFilter.FILTER_ACCEPT : NodeFilter.FILTER_REJECT,
    });
    while (caminante.nextNode()) nodos.push(caminante.currentNode);
    for (const nodo of nodos) {
      if (!pendientes.length) break;
      let resto = nodo.nodeValue;
      const trozos = [];
      for (;;) {
        let mejor = null;
        for (const t of pendientes) {
          const m = t.rx.exec(resto);
          if (m && m[0] && (!mejor || m.index < mejor.m.index || (m.index === mejor.m.index && m[0].length > mejor.m[0].length))) mejor = { t, m };
        }
        if (!mejor) break;
        trozos.push(resto.slice(0, mejor.m.index), botonDeTermino(mejor.t, mejor.m[0]));
        resto = resto.slice(mejor.m.index + mejor.m[0].length);
        pendientes = pendientes.filter((t) => t !== mejor.t);
        if (!pendientes.length) break;
      }
      if (trozos.length) nodo.replaceWith(...trozos, resto);
    }
  }

  // Las pantallas se repintan y algunas se llenan después (candidaturas, búsqueda): se vuelve a mirar la pantalla activa cuando cambia.
  let temporizadorGlosario = 0;
  function vigilarGlosario() {
    const principal = document.getElementById("contenido");
    if (!principal) return;
    new MutationObserver(() => {
      clearTimeout(temporizadorGlosario);
      temporizadorGlosario = setTimeout(() => aplicarGlosario(document.querySelector(".pantalla.activa")), 250);
    }).observe(principal, { childList: true, subtree: true });
  }

  // ---------------------------------------------------------------- tema
  function iniciarTema() {
    const selector = $("tema");
    if (!selector) return;
    let guardado = "auto";
    try { const t = localStorage.getItem("fj-tema"); if (t === "claro" || t === "oscuro") guardado = t; } catch (e) { /* sin almacenamiento */ }
    selector.value = guardado;
    selector.addEventListener("change", () => {
      const raiz = document.documentElement;
      if (selector.value === "auto") raiz.removeAttribute("data-tema"); else raiz.setAttribute("data-tema", selector.value);
      try { if (selector.value === "auto") localStorage.removeItem("fj-tema"); else localStorage.setItem("fj-tema", selector.value); } catch (e) { /* no se guarda */ }
      document.querySelectorAll("iframe.marco").forEach(temaDelMarco);
    });
  }

  // «Saltar al contenido»: el enlace no puede usar #contenido (el panel usa el # para las pantallas), así que mueve el foco con el script.
  const saltar = document.querySelector(".saltar");
  if (saltar) saltar.addEventListener("click", (ev) => { ev.preventDefault(); enfocar($("contenido")); });

  // ---------------------------------------------------------------- arranque
  iniciarTema();
  vigilarGlosario();
  window.addEventListener("hashchange", mostrar);
  const menuMovil = $("menu-movil");
  if (menuMovil) menuMovil.addEventListener("change", () => { location.hash = "#" + menuMovil.value; });
  window.addEventListener("resize", ajustarMarcos);
  (async function iniciar() {
    mostrar();
    try { await recargar(); }
    catch (e) { avisar(e.message); }
  })();
})();
