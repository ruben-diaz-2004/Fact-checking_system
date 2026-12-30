// Mapa de pruebas. Pide primero los fragmentos (rápido) y después el veredicto de qwen3:8b, y pinta cada cosa según llega.
"use strict";

const EJEMPLOS = [
  "Medusa fue decapitada por Perseo",
  "Thor is the son of Odin",
  "Afrodita es hija de Zeus y Dione",
  "Hefesto es hijo de Hera y no tiene padre",
  "Zeus's favourite food was roasted chestnuts",
];

const POSTURAS = {
  apoya: { icono: "✓", dice: "Apoya" },
  contradice: { icono: "✕", dice: "Contradice" },
  no_dice_nada: { icono: "–", dice: "No dice nada" },
  sin_color: { icono: "?", dice: "Sin clasificar" },
};
const COLOR_VEREDICTO = { verdadero: "apoya", falso: "contradice", sin_informacion: "no_dice_nada" };

// Geometría, en las unidades del dibujo (1240 x 620)
const CX = 620, CY = 310, RADIO = 142;
const DISTANCIAS = [52, 92, 132, 172, 212];          // del borde del medallón a cada puesto
const ANGULOS = [-58, -147, 30, 153, -8];          // grados; repartidos para que los rótulos no se pisen

const $ = (id) => document.getElementById(id);
let turno = 0;              // si se pregunta otra cosa, lo que llegue de la anterior se ignora
let mapa = null, respuesta = null, abierto = null;

function crea(etiqueta, clase, texto) {
  const e = document.createElement(etiqueta);
  if (clase) e.className = clase;
  if (texto !== undefined) e.textContent = texto;     // siempre como texto: nada de lo recuperado se interpreta como HTML
  return e;
}
function svg(etiqueta, atributos, padre) {
  const e = document.createElementNS("http://www.w3.org/2000/svg", etiqueta);
  for (const [k, v] of Object.entries(atributos)) e.setAttribute(k, v);
  padre.append(e);
  return e;
}
const posturaDe = (f) => f.postura || "sin_color";
const segundos = (s) => s.toLocaleString("es", { minimumFractionDigits: 1, maximumFractionDigits: 1 }) + " s";

// --- Dibujo fijo ---------------------------------------------------------------

function greca(radio, alto, vueltas) {
  // Una unidad de la greca en una cuadrícula de 4 x 3, doblada alrededor del círculo
  const unidad = [[0, 0], [0, 3], [3, 3], [3, 1], [2, 1], [2, 2], [1, 2], [1, 0], [4, 0]];
  const puntos = [];
  for (let n = 0; n < vueltas; n++) {
    for (const [u, v] of unidad) {
      const a = ((n + u / 4) / vueltas) * 2 * Math.PI, r = radio + (v / 3) * alto;
      puntos.push(`${(CX + r * Math.cos(a)).toFixed(1)},${(CY + r * Math.sin(a)).toFixed(1)}`);
    }
  }
  return "M" + puntos.join("L") + "Z";
}

function dibujaFondo() {
  const d = $("dibujo");
  DISTANCIAS.forEach((x) => svg("circle", { class: "anillo", cx: CX, cy: CY, r: RADIO + x }, d));
  svg("g", { id: "lazos" }, d);
  svg("circle", { class: "medallon", cx: CX, cy: CY, r: RADIO - 3 }, d);
  svg("path", { class: "greca", d: greca(RADIO - 24, 14, 36) }, svg("g", { class: "giro" }, d));
  svg("circle", { id: "halo", class: "halo", cx: CX, cy: CY, r: RADIO - 2 }, d);
}

function escala() {
  const m = $("marco");
  $("escena").style.setProperty("--escala", Math.min(m.clientWidth / 1240, m.clientHeight / 620));
}

// --- De quién es cada fragmento ---------------------------------------------------

function quien(f) {
  if (!f.fuente_antigua) return `${f.fuente}, sin fuente antigua identificada`;
  const nombres = f.fuente_antigua.nombres.join(", ");
  return f.fuente_antigua.tipo === "texto" ? `Fuente antigua: ${nombres}` : `La frase cita: ${nombres}`;
}
const citado = (f) => Boolean(respuesta && respuesta.fuentes.some((x) => x.chunk_id === f.chunk_id));

// --- Pintar ------------------------------------------------------------------------

function pintaNodos() {
  $("nodos").replaceChildren();
  $("lazos").replaceChildren();
  mapa.fragmentos.forEach((f, i) => {
    const postura = posturaDe(f), angulo = (ANGULOS[i % 5] * Math.PI) / 180;
    const radio = RADIO + DISTANCIAS[Math.min(i, 4)];
    const x = CX + radio * Math.cos(angulo), y = CY + radio * Math.sin(angulo);
    svg("line", { class: `lazo ${postura}`, x1: CX + RADIO * Math.cos(angulo), y1: CY + RADIO * Math.sin(angulo), x2: x, y2: y }, $("lazos"));

    const nodo = crea("div", `nodo ${postura}${x < CX ? " izquierda" : ""}`);
    nodo.id = "nodo-" + i;
    nodo.style.cssText = `--x:${x}px;--y:${y}px;--retraso:${i * 90}ms`;
    const boton = crea("button");
    boton.type = "button";
    const rotulo = crea("span", "rotulo");
    rotulo.append(crea("span", "dice", `${f.puesto}.º · ${POSTURAS[postura].dice}`), crea("b", "", f.titulo), crea("span", "de", f.fuente));
    boton.append(crea("span", "bola", POSTURAS[postura].icono), rotulo);
    boton.onclick = () => abre(i, boton);
    nodo.append(boton);
    $("nodos").append(nodo);
  });
}

function pintaVersiones() {
  $("versiones").hidden = $("aviso-versiones").hidden = !mapa.enfrentadas;
  for (const [id, postura] of [["a-favor", "apoya"], ["en-contra", "contradice"]]) {
    $(id).replaceChildren(...mapa.fragmentos.flatMap((f, i) => {
      if (f.postura !== postura) return [];
      const v = crea("button", "version");
      v.type = "button";
      v.append(crea("q", "", f.frase), crea("span", "quien", quien(f)), crea("span", "", `${f.puesto}.º · ${f.titulo} (${f.fuente})`));
      v.onclick = () => abre(i, v);
      return [v];
    }));
  }
}

function pintaVeredicto() {
  const color = COLOR_VEREDICTO[respuesta.veredicto] || "sin_color";
  $("veredicto").textContent = respuesta.veredicto_texto;
  $("veredicto").className = color;
  $("veredicto").hidden = false;
  $("halo").setAttribute("class", `halo ${color}`);
  $("estado").textContent = "según " + respuesta.modelo;
  mapa.fragmentos.forEach((f, i) => {
    if (!citado(f)) return;
    $("nodo-" + i).classList.add("citado");
    $("nodo-" + i).querySelector(".rotulo").append(crea("span", "cita", "Lo cita qwen3"));
  });
  $("respuesta").hidden = false;
  $("explicacion").textContent = respuesta.explicacion;
  $("prueba").hidden = !respuesta.prueba;
  $("prueba").textContent = `«${respuesta.prueba}»`;
  $("discrepancia").textContent = discrepancia();
}

// Cuándo se avisa de que los dos modelos no dicen lo mismo. No cambia ninguno: solo lo cuenta
function discrepancia() {
  if (!mapa.con_postura) return "";
  const n = (p) => mapa.fragmentos.filter((f) => f.postura === p).length;
  const favor = n("apoya"), contra = n("contradice");
  const choca = { verdadero: contra > 0 || favor === 0, falso: favor > 0 || contra === 0, sin_informacion: favor + contra > 0 }[respuesta.veredicto];
  if (!choca) return "";
  return `Los dos modelos no coinciden del todo. qwen3:8b responde «${respuesta.veredicto_texto.toLowerCase()}», y el LoRA ve ` +
    `${favor} a favor y ${contra} en contra entre los ${mapa.fragmentos.length} fragmentos. Se muestra tal cual.`;
}

// --- Ficha de un fragmento ------------------------------------------------------------

function busca(texto, trozo) {
  // Sin mirar mayúsculas ni espacios; null si no es copia literal
  const palabras = (trozo || "").trim().split(/\s+/).filter(Boolean).map((p) => p.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
  const m = palabras.length ? new RegExp(palabras.join("\\s+"), "i").exec(texto) : null;
  return m && [m.index, m.index + m[0].length];
}

function abre(i, origen) {
  const f = mapa.fragmentos[i], postura = posturaDe(f);
  cierra();
  abierto = { i, origen };
  $("nodo-" + i).classList.add("abierto");
  const ficha = $("ficha");
  ficha.className = postura + ($("nodo-" + i).classList.contains("izquierda") ? "" : " izquierda");
  $("ficha-postura").textContent = `${POSTURAS[postura].icono} ${POSTURAS[postura].dice}${f.postura ? ", según el LoRA" : ""}`;
  $("ficha-titulo").textContent = f.titulo;
  $("ficha-fuente").textContent = [f.fuente, f.seccion, `puesto ${f.puesto} en la búsqueda`].filter(Boolean).join(" · ");
  $("ficha-antigua").textContent = quien(f);

  // Se marca la frase que copió qwen3, si está aquí, y la más parecida a la afirmación, si no se pisan
  const prueba = respuesta && busca(f.texto, respuesta.prueba), cercana = busca(f.texto, f.frase);
  const marcas = prueba ? [[...prueba, "prueba"]] : [];
  if (cercana && !(prueba && cercana[0] < prueba[1] && prueba[0] < cercana[1])) marcas.push([...cercana, ""]);
  marcas.sort((a, b) => a[0] - b[0]);
  const texto = $("ficha-texto"), claves = $("ficha-claves");
  texto.replaceChildren();
  claves.replaceChildren();
  let desde = 0;
  for (const [a, b, clase] of marcas) {
    texto.append(f.texto.slice(desde, a), crea("mark", clase, f.texto.slice(a, b)));
    claves.append(crea("mark", clase, clase ? "frase que copia qwen3" : "frase más parecida a la afirmación"), " ");
    desde = b;
  }
  texto.append(f.texto.slice(desde));

  $("ficha-enlace").hidden = !/^https?:/.test(f.url);
  $("ficha-enlace").href = f.url;
  ficha.hidden = false;
  ficha.scrollTop = 0;
  ficha.focus({ preventScroll: true });
}

function cierra() {
  if (!abierto) return;
  $("ficha").hidden = true;
  $("nodo-" + abierto.i)?.classList.remove("abierto");
  if (abierto.origen.isConnected) abierto.origen.focus({ preventScroll: true });
  abierto = null;
}

// --- Consulta ----------------------------------------------------------------------------

async function pide(ruta, afirmacion) {
  let r;
  try {
    r = await fetch(ruta, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ afirmacion }) });
  } catch {
    throw new Error("El programa no responde. ¿Sigue abierto factcheck mapa?");
  }
  const datos = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(typeof datos.detail === "string" ? datos.detail : `Error ${r.status}`);
  return datos;
}

async function comprueba(afirmacion) {
  afirmacion = afirmacion.trim();
  if (!afirmacion) return;
  const mio = ++turno;
  cierra();
  mapa = respuesta = null;
  $("afirmacion").value = afirmacion;
  $("nodos").replaceChildren();
  $("lazos").replaceChildren();
  for (const id of ["veredicto", "respuesta", "versiones", "aviso-versiones"]) $(id).hidden = true;
  $("halo").setAttribute("class", "halo");
  $("tiempos").textContent = "";
  $("texto-afirmacion").textContent = afirmacion;
  $("texto-afirmacion").title = afirmacion;
  $("texto-afirmacion").className = afirmacion.length > 45 ? "larga" : "";
  $("estado").textContent = "Buscando pruebas…";
  $("escena").classList.add("trabajando");
  window.scrollTo({ top: 0 });
  try {
    const recibido = await pide("/fragmentos", afirmacion);
    if (mio !== turno) return;
    mapa = recibido;
    pintaNodos();
    pintaVersiones();
    const t = mapa.segundos;
    const partes = [`búsqueda ${segundos(t.busqueda)}`, mapa.con_postura ? `LoRA ${segundos(t.postura)}` : "LoRA no disponible: fragmentos sin clasificar"];
    $("tiempos").textContent = partes.join(" · ");
    $("estado").textContent = "qwen3:8b está leyendo las pruebas…";

    const inicio = performance.now();
    const veredicto = await pide("/verificar", afirmacion);
    if (mio !== turno) return;
    respuesta = veredicto;
    pintaVeredicto();
    $("tiempos").textContent = [...partes, `qwen3:8b ${segundos((performance.now() - inicio) / 1000)}`].join(" · ");
  } catch (e) {
    if (mio !== turno) return;
    $("estado").textContent = mapa ? "Sin veredicto: qwen3:8b no responde" : e.message;
    if (mapa) $("tiempos").textContent += " · " + e.message;
  } finally {
    if (mio === turno) $("escena").classList.remove("trabajando");
  }
}

// --- Banco de afirmaciones -------------------------------------------------------------------
// Solo trae afirmaciones y categorías. Qué hay de cierto en ellas lo dice el sistema al comprobarlas

const FILTROS = {
  mitologia: ["Toda la mitología", { griega: "Griega", romana: "Romana", nordica: "Nórdica" }],
  tema: ["Todos los temas", { dioses: "Dioses", heroes: "Héroes", criaturas: "Criaturas", parentescos: "Parentescos", muertes: "Muertes",
    lugares: "Lugares y viajes", objetos: "Objetos" }],
  idioma: ["Los dos idiomas", { es: "Español", en: "Inglés" }],
  dificultad: ["Fáciles y difíciles", { facil: "Fáciles", dificil: "Difíciles" }],
};
let banco = [], ultimaAlAzar = null;

const sinTildes = (t) => t.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();

function elegidas() {
  const palabras = sinTildes($("busca-banco").value).split(/\s+/).filter(Boolean);
  return banco.filter((a) => Object.keys(FILTROS).every((c) => !$("filtro-" + c).value || a[c] === $("filtro-" + c).value) &&
    palabras.every((p) => sinTildes(a.afirmacion).includes(p)));
}

function pintaBanco() {
  const lista = elegidas();
  $("cuantas").textContent = lista.length ? `${lista.length} de ${banco.length} afirmaciones. Pulsa una para comprobarla.` :
    "Ninguna afirmación encaja. Prueba con otra palabra o quita algún filtro.";
  $("lista-banco").replaceChildren(...lista.map((a) => {
    const b = crea("button", "", a.afirmacion);
    b.type = "button";
    b.append(crea("span", "", ["mitologia", "tema", "idioma"].map((c) => FILTROS[c][1][a[c]]).join(" · ")));
    b.onclick = () => { muestraBanco(false); comprueba(a.afirmacion); };
    const li = crea("li");
    li.append(b);
    return li;
  }));
}

function muestraBanco(abrir) {
  $("banco").hidden = !abrir;
  $("abre-banco").setAttribute("aria-expanded", abrir);
  if (abrir) $("busca-banco").focus();
}

function alAzar() {
  // Entre las que dejan los filtros, sin repetir la última. Si no queda ninguna, entre todas
  if (!banco.length) return;      // aún no ha llegado
  const lista = elegidas(), entre= lista.length ? lista : banco;
  const nuevas = entre.filter((a) => a !== ultimaAlAzar), donde = nuevas.length ? nuevas : entre;
  ultimaAlAzar = donde[Math.floor(Math.random() * donde.length)];
  muestraBanco(false);
  comprueba(ultimaAlAzar.afirmacion);
}

function limpiaFiltros() {
  $("busca-banco").value = "";
  for (const c of Object.keys(FILTROS)) $("filtro-" + c).value = "";
  pintaBanco();
}

async function preparaBanco() {
  for (const [campo, [todas, valores]] of Object.entries(FILTROS)) {
    const s = $("filtro-" + campo);
    for (const [valor, nombre] of [["", todas], ...Object.entries(valores)]) s.append(new Option(nombre, valor));
    s.onchange = pintaBanco;
  }
  $("busca-banco").oninput = pintaBanco;
  $("limpia-filtros").onclick = limpiaFiltros;
  $("abre-banco").onclick = () => muestraBanco($("banco").hidden);
  $("al-azar").onclick = alAzar;
  try {
    const r = await fetch("/banco");
    if (!r.ok) throw new Error();
    banco = await r.json();
    $("abre-banco").textContent = `Explorar el banco (${banco.length} afirmaciones)`;
    pintaBanco();
  } catch {
    $("abre-banco").hidden = $("al-azar").hidden = true;      // sin banco se puede seguir escribiendo a mano
  }
}

// --- Arranque --------------------------------------------------------------------------------

dibujaFondo();
escala();
addEventListener("resize", escala);
EJEMPLOS.forEach((e) => {
  const b = crea("button", "", e);
  b.type = "button";
  b.onclick = () => comprueba(e);
  $("ejemplos").append(b);
});
preparaBanco();
$("formulario").onsubmit = (e) => { e.preventDefault(); comprueba($("afirmacion").value); };
$("cerrar").onclick = cierra;
addEventListener("keydown", (e) => { if (e.key === "Escape") { if (abierto) cierra(); else if (!$("banco").hidden) { muestraBanco(false); $("abre-banco").focus(); } } });
// Un enlace del tipo /?q=Thor%20is%20the%20son%20of%20Odin comprueba la afirmación al abrirlo
const inicial = new URLSearchParams(location.search).get("q");
if (inicial) comprueba(inicial); else $("afirmacion").focus();
