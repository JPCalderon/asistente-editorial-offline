/* Asistente editorial — interfaz (Vue 3, sin compilación, sin recursos externos). */
const { createApp, ref, reactive, computed, watch, onMounted, nextTick } = Vue;

// ------------------------------------------------------------------ utilidades
async function api(metodo, url, cuerpo, esFormulario = false) {
  const opciones = { method: metodo, headers: {} };
  if (cuerpo !== undefined) {
    if (esFormulario) opciones.body = cuerpo;
    else { opciones.body = JSON.stringify(cuerpo); opciones.headers["Content-Type"] = "application/json"; }
  }
  const r = await fetch(url, opciones);
  const tipo = r.headers.get("content-type") || "";
  const datos = tipo.includes("json") ? await r.json() : await r.text();
  if (!r.ok) throw new Error((datos && datos.detalle) || (datos && datos.detail) || `Error ${r.status}`);
  return datos;
}
const fecha = (iso) => iso ? new Date(iso).toLocaleString("es-AR", { dateStyle: "medium", timeStyle: "short" }) : "";
const vn = (n) => "v" + String(n).padStart(3, "0");
const rn = (n) => "r" + String(n).padStart(3, "0");
const TIPOS_VERSION = { "original": "Original", "revision-lt": "Revisión", "manual": "Corrección manual", "formato": "Formato aplicado" };
const ACCIONES = [
  { id: "cambio", titulo: "Aplicar como cambio", ayuda: "Se aplica en la copia como control de cambios; se acepta o rechaza en Word." },
  { id: "comentario", titulo: "Dejar como comentario", ayuda: "Queda como comentario de Word para que decida quien corrige." },
  { id: "alerta", titulo: "Solo alertar en el informe", ayuda: "Aparece en el informe, pero no se escribe en la copia de Word." },
  { id: "ignorar", titulo: "Ignorar", ayuda: "La regla no se ejecuta." },
];
const PAQUETES = { "LT-ES": "LanguageTool", "APA7": "APA 7", "RAE": "RAE", "FUNDEU": "Fundéu", "RE-ESTILO": "Hoja de estilo", "RE-FORMATO": "Formato" };
const nombrePaquete = (p) => PAQUETES[p] || p;
const TIPOS_ELEMENTO = { titulo: "Título", encabezado1: "Encabezado 1", encabezado2: "Encabezado 2", encabezado3: "Encabezado 3+",
  encabezado_referencias: "Título «Referencias»", referencia: "Referencia", cita_bloque: "Cita en bloque", resumen: "Resumen",
  palabras_clave: "Palabras clave", etiqueta: "Etiqueta", epigrafe: "Epígrafe", cuerpo: "Cuerpo" };
const TIPOS_CAMBIO = { ortotipografica: "Ortotipográfica", puntuacion: "Puntuación", mayusculas: "Mayúsculas", ortografica: "Ortográfica",
  sustitucion_lexica: "Sustitución léxica", insercion: "Inserción", eliminacion: "Eliminación", reformulacion: "Reformulación" };
const RETRO = [["", "—"], ["aceptada", "Aceptada"], ["rechazada", "Rechazada"], ["modificada", "Modificada"],
  ["falso_positivo", "Falso positivo"], ["excepcion", "Excepción"], ["alerta_util", "Alerta útil"]];
function guardarLocal(clave, valor) { try { sessionStorage.setItem(clave, JSON.stringify(valor)); } catch (_) { /* sin almacenamiento */ } }
function leerLocal(clave) { try { const v = sessionStorage.getItem(clave); sessionStorage.removeItem(clave); return v ? JSON.parse(v) : null; } catch (_) { return null; } }
const mostrarSugerencia = (s) => s.trim() === "" ? (s === " " ? "«␣» (un espacio)" : "(eliminar)") : s;
const nombreAccion = (a) => ({ cambio: "Cambio controlado", comentario: "Comentario", alerta: "Alerta (informe)", omitida: "Omitida", ignorar: "Ignorar" }[a] || a);

function partirContexto(o) {
  const i = o.contexto.indexOf(o.fragmento);
  if (i < 0 || !o.fragmento) return { antes: o.contexto, marca: "", despues: "" };
  return { antes: o.contexto.slice(0, i), marca: o.fragmento, despues: o.contexto.slice(i + o.fragmento.length) };
}

function leerRuta() {
  const [camino, consulta] = (location.hash.replace(/^#\/?/, "") || "documentos").split("?");
  const partes = camino.split("/").map(decodeURIComponent);
  return { vista: partes[0] || "documentos", partes: partes.slice(1),
           params: Object.fromEntries(new URLSearchParams(consulta || "")) };
}

// ------------------------------------------------------------------ Documentos
const VistaDocumentos = {
  props: ["ruta", "estado"], emits: ["aviso"],
  setup(_, { emit }) {
    const fuentes = ref([]), docs = ref(null), expedientes = ref(null), error = ref("");
    const pestana = ref(""), sobre = ref(false), subiendo = ref(false);
    const entrada = ref(null), entradaCarpeta = ref(null);
    const nueva = reactive({ ruta: "", nombre: "" });
    const disponibles = computed(() => fuentes.value.filter(f => f.disponible || f.tipo === "carpeta"));
    const actual = computed(() => fuentes.value.find(f => f.id === pestana.value));
    async function cargarDocs() {
      docs.value = null; error.value = "";
      if (!actual.value) return;
      try { docs.value = await api("GET", `/api/fuentes/${actual.value.id}/documentos`); }
      catch (e) { error.value = e.message; docs.value = []; }
    }
    async function cargar() {
      try {
        fuentes.value = await api("GET", "/api/fuentes");
        expedientes.value = await api("GET", "/api/expedientes");
        if (!pestana.value || (!actual.value && !["subir", "agregar"].includes(pestana.value)))
          pestana.value = disponibles.value.length ? disponibles.value[0].id : "agregar";
        await cargarDocs();
      } catch (e) { emit("aviso", e.message, true); }
    }
    watch(pestana, cargarDocs);
    async function ingresar(d) {
      try {
        const e = await api("POST", `/api/fuentes/${actual.value.id}/ingresar`, { ruta: d.ruta });
        emit("aviso", `Ingresado: ${e.titulo}`);
        location.hash = `#/expediente/${e.id}`;
      } catch (e) { emit("aviso", e.message, true); }
    }
    async function agregarCarpeta() {
      try {
        const f = await api("POST", "/api/fuentes/carpetas", { ruta: nueva.ruta, nombre: nueva.nombre });
        emit("aviso", `Carpeta agregada: ${f.nombre}`);
        nueva.ruta = ""; nueva.nombre = ""; pestana.value = f.id; await cargar();
      } catch (e) { emit("aviso", e.message, true); }
    }
    async function quitarCarpeta() {
      if (!confirm(`¿Quitar «${actual.value.nombre}» de la lista? La carpeta y sus archivos no se borran.`)) return;
      try { await api("DELETE", `/api/fuentes/carpetas/${actual.value.id}`); pestana.value = ""; await cargar(); }
      catch (e) { emit("aviso", e.message, true); }
    }
    async function subir(archivos) {
      const lista = [...(archivos || [])].filter(a => a.name.toLowerCase().endsWith(".docx") && !a.name.startsWith("~$"));
      if (!lista.length) return emit("aviso", "No hay archivos .docx para subir.", true);
      subiendo.value = true;
      for (const a of lista) {
        const f = new FormData(); f.append("archivo", a);
        try { const e = await api("POST", "/api/expedientes", f, true); emit("aviso", `Ingresado: ${e.titulo}`); }
        catch (e) { emit("aviso", `${a.name}: ${e.message}`, true); }
      }
      subiendo.value = false; await cargar();
    }
    const soltar = (ev) => { sobre.value = false; subir(ev.dataTransfer.files); };
    onMounted(cargar);
    return { fuentes, disponibles, actual, docs, error, expedientes, pestana, sobre, subiendo, entrada, entradaCarpeta,
             nueva, ingresar, agregarCarpeta, quitarCarpeta, subir, soltar, cargarDocs, fecha };
  },
  template: `
  <div>
    <div class="encabezado-pagina">
      <p class="etiqueta">Documentos</p>
      <h1>Artículos en revisión</h1>
      <p class="bajada">Ingresá un artículo y revisalo con LanguageTool, sin conexión a internet.</p>
      <p class="secundario">Al ingresarlo se guarda una copia como versión original: el archivo de tu carpeta no se modifica.
        Cada revisión o corrección queda como una versión nueva.</p>
    </div>
    <div class="rejilla lateral">
      <section class="tarjeta">
        <h2>Ingresar documento</h2>
        <div class="pestanas" role="tablist">
          <button v-for="f in disponibles" :key="f.id" role="tab" :class="{activa: pestana===f.id}" @click="pestana=f.id">{{ f.nombre }}</button>
          <button role="tab" :class="{activa: pestana==='subir'}" @click="pestana='subir'">Subir archivo</button>
          <button role="tab" :class="{activa: pestana==='agregar'}" @click="pestana='agregar'">+ Agregar carpeta</button>
          <button role="tab" v-for="f in fuentes.filter(f => f.tipo==='prevista')" :key="f.id" disabled :title="f.descripcion">{{ f.nombre }}</button>
        </div>

        <div v-if="actual">
          <div class="fila separar">
            <p class="secundario pequeno" style="margin:0">Archivos .docx en <code>{{ actual.ubicacion }}</code></p>
            <span class="fila">
              <button class="boton chico contorno" @click="cargarDocs">Actualizar</button>
              <button v-if="actual.tipo==='carpeta'" class="enlace pequeno" @click="quitarCarpeta">Quitar de la lista</button>
            </span>
          </div>
          <p v-if="actual.nube" class="aviso error pequeno">
            <strong>Esta carpeta parece sincronizada con {{ actual.nube }}.</strong> Los artículos que pongas aquí
            se copian a la nube de ese servicio, por fuera de este programa. Para artículos inéditos, usá una carpeta
            que no se sincronice.</p>
          <p v-if="error" class="aviso error pequeno">{{ error }}</p>
          <p v-else-if="docs===null" class="cargando">Buscando documentos…</p>
          <p v-else-if="!docs.length" class="secundario">No hay archivos .docx. Copiá los artículos en esa carpeta y tocá «Actualizar».</p>
          <ul class="lista-docs">
            <li v-for="d in docs || []" :key="d.ruta">
              <span>{{ d.ruta }} <span class="secundario pequeno">· {{ Math.round(d.bytes/1024) }} KB</span></span>
              <a v-if="d.ingresado_en" class="boton chico contorno" :href="'#/expediente/' + d.ingresado_en">Ya ingresado · abrir</a>
              <button v-else class="boton chico" @click="ingresar(d)">Ingresar</button>
            </li>
          </ul>
        </div>

        <div v-else-if="pestana==='subir'" class="pila">
          <div class="zona-archivo" :class="{sobre}" @dragover.prevent="sobre=true" @dragleave="sobre=false"
               @drop.prevent="soltar" @click="entrada.click()" tabindex="0" @keydown.enter="entrada.click()">
            <p><strong>Arrastrá aquí archivos .docx</strong><br><span class="secundario">o hacé clic para elegirlos</span></p>
            <p v-if="subiendo" class="cargando">Subiendo…</p>
          </div>
          <input ref="entrada" type="file" accept=".docx" multiple hidden @change="subir($event.target.files)">
          <p><button class="boton contorno" @click="entradaCarpeta.click()">Subir una carpeta completa</button>
            <span class="secundario pequeno"> · se ingresan todos sus .docx</span></p>
          <input ref="entradaCarpeta" type="file" webkitdirectory multiple hidden @change="subir($event.target.files)">
        </div>

        <div v-else-if="pestana==='agregar'" class="pila">
          <p class="secundario">Agregá una carpeta de esta computadora donde guardás los artículos. Va a aparecer como pestaña y
            podrás ingresar sus documentos. La carpeta no se modifica.</p>
          <label class="pila"><strong>Ruta completa de la carpeta</strong>
            <input type="text" v-model="nueva.ruta" placeholder="Ej.: C:\\Users\\nombre\\Documents\\Articulos" @keydown.enter="agregarCarpeta">
            <span class="secundario pequeno">En Windows: abrí la carpeta en el Explorador, hacé clic en la barra de dirección, copiá y pegá aquí.</span>
            <span class="secundario pequeno">Para artículos inéditos, evitá carpetas sincronizadas con la nube (OneDrive, Dropbox, Google Drive, iCloud).
              El programa avisa cuando la ruta lo indica, pero no puede detectar todos los casos.</span>
          </label>
          <label class="pila"><strong>Nombre para mostrar (opcional)</strong>
            <input type="text" v-model="nueva.nombre" placeholder="Ej.: Número 3 · artículos libres"></label>
          <p><button class="boton" @click="agregarCarpeta">Agregar carpeta</button></p>
        </div>
        <div class="aviso pequeno" style="margin-top:14px">Próximamente: ingreso desde Google Drive.</div>
      </section>
      <section>
        <h2>Expedientes</h2>
        <p v-if="expedientes===null" class="cargando">Cargando…</p>
        <p v-else-if="!expedientes.length" class="secundario">Todavía no hay documentos ingresados.</p>
        <div class="pila">
          <a v-for="e in expedientes" :key="e.id" class="tarjeta" :href="'#/expediente/' + e.id" style="display:block;text-decoration:none;color:inherit">
            <div class="fila separar">
              <h3 style="margin:0">{{ e.titulo }}</h3>
              <span class="insignia gris">{{ e.fuente.fuente || e.fuente.tipo }}</span>
            </div>
            <p class="secundario pequeno" style="margin:4px 0 0">{{ e.versiones }} versiones · {{ e.revisiones }} revisiones · actualizado {{ fecha(e.actualizado) }}</p>
          </a>
        </div>
      </section>
    </div>
  </div>`,
};

// ------------------------------------------------------------------ Expediente
const VistaExpediente = {
  props: ["ruta", "estado"], emits: ["aviso"],
  setup(props, { emit }) {
    const e = ref(null), revisando = ref(null), integridad = ref(null);
    const nueva = reactive({ archivo: null, deriva_de: null, nota: "" });
    const modelo = ref(null), modeloDe = ref(null), seleccion = ref([]), aplicando = ref(false);
    const comp = reactive({ a: null, b: null }), comparacion = ref(null), comparaciones = ref([]), limiteCambios = ref(100);
    const id = computed(() => props.ruta.partes[0]);
    async function cargar() {
      try {
        e.value = await api("GET", `/api/expedientes/${id.value}`); nueva.deriva_de = e.value.versiones.at(-1).n;
        comp.a = comp.a || e.value.versiones[0].n; comp.b = comp.b || e.value.versiones.at(-1).n;
        comparaciones.value = await api("GET", `/api/expedientes/${id.value}/comparaciones`);
      } catch (err) { emit("aviso", err.message, true); }
    }
    async function revisar(n) {
      revisando.value = n;
      try {
        const r = await api("POST", `/api/expedientes/${id.value}/revisar`, { version: n });
        emit("aviso", `Revisión ${rn(r.n)} lista: ${r.observaciones} observaciones`);
        location.hash = `#/revision/${id.value}/${r.n}`;
      } catch (err) { emit("aviso", err.message, true); }
      revisando.value = null;
    }
    async function subirVersion() {
      if (!nueva.archivo) return emit("aviso", "Elegí un archivo .docx", true);
      const f = new FormData();
      f.append("archivo", nueva.archivo); f.append("deriva_de", nueva.deriva_de); f.append("nota", nueva.nota);
      try {
        const v = await api("POST", `/api/expedientes/${id.value}/versiones`, f, true);
        emit("aviso", `Versión ${vn(v.n)} guardada`); nueva.archivo = null; nueva.nota = ""; await cargar();
      } catch (err) { emit("aviso", err.message, true); }
    }
    async function verificar() {
      try { integridad.value = await api("GET", `/api/expedientes/${id.value}/verificar`); }
      catch (err) { emit("aviso", err.message, true); }
    }
    const revisionDe = (v) => e.value.revisiones.find(r => r.version_generada === v.n);
    async function verModelo(n) {
      modeloDe.value = n; modelo.value = null; seleccion.value = [];
      try {
        modelo.value = await api("GET", `/api/expedientes/${id.value}/versiones/${n}/modelo`);
        seleccion.value = modelo.value.formato.filter(f => f.aplicable && !f.ok).map(f => f.elemento + "|" + f.propiedad);
        await nextTick(); document.getElementById("panel-modelo")?.scrollIntoView({ behavior: "smooth" });
      } catch (err) { emit("aviso", err.message, true); }
    }
    async function aplicarFormato() {
      if (!seleccion.value.length) return emit("aviso", "Elegí qué propiedades aplicar.", true);
      aplicando.value = true;
      try {
        const v = await api("POST", `/api/expedientes/${id.value}/formato`,
          { version: modeloDe.value, seleccion: seleccion.value.map(s => s.split("|")) });
        emit("aviso", `Formato aplicado en la versión nueva ${vn(v.n)} (el texto no cambió)`); modelo.value = null; await cargar();
      } catch (err) { emit("aviso", err.message, true); }
      aplicando.value = false;
    }
    async function comparar() {
      try {
        comparacion.value = await api("POST", `/api/expedientes/${id.value}/comparar`, { a: comp.a, b: comp.b });
        limiteCambios.value = 100; comparaciones.value = await api("GET", `/api/expedientes/${id.value}/comparaciones`);
      } catch (err) { emit("aviso", err.message, true); }
    }
    async function abrirComparacion(n) {
      try { comparacion.value = await api("GET", `/api/expedientes/${id.value}/comparaciones/${n}`); limiteCambios.value = 100; }
      catch (err) { emit("aviso", err.message, true); }
    }
    async function crearRegla(p) {
      try { const r = await api("POST", "/api/candidatas/regla", p); guardarLocal("regla-nueva", r); location.hash = "#/reglas?pestana=nueva"; }
      catch (err) { emit("aviso", err.message, true); }
    }
    watch(id, cargar); onMounted(cargar);
    return { e, revisando, integridad, nueva, revisar, subirVersion, verificar, revisionDe, fecha, vn, rn, TIPOS_VERSION,
             modelo, modeloDe, seleccion, aplicando, verModelo, aplicarFormato, comp, comparacion, comparaciones, comparar,
             abrirComparacion, crearRegla, limiteCambios, TIPOS_ELEMENTO, TIPOS_CAMBIO, partirContexto,
             ltActivo: computed(() => props.estado && props.estado.languagetool.activo) };
  },
  template: `
  <div v-if="!e" class="cargando">Cargando…</div>
  <div v-else>
    <div class="encabezado-pagina">
      <p class="etiqueta"><a href="#/documentos">Documentos</a> · Expediente</p>
      <h1>{{ e.titulo }}</h1>
      <p class="secundario">Ingresado {{ fecha(e.creado) }} desde «{{ e.fuente.fuente || e.fuente.tipo }}» ({{ e.fuente.ruta }}) por {{ e.usuario }}</p>
    </div>
    <div class="rejilla dos">
      <section class="tarjeta">
        <div class="fila separar"><h2>Versiones</h2>
          <button class="boton chico contorno" @click="verificar">Verificar integridad</button></div>
        <p v-if="integridad" :class="integridad.every(x => x.integro) ? 'ok' : 'mal'">
          {{ integridad.every(x => x.integro) ? 'Todas las versiones están íntegras (huella SHA-256 verificada).' : 'Atención: hay versiones alteradas o faltantes.' }}
        </p>
        <ol class="linea-tiempo">
          <li v-for="v in [...e.versiones].reverse()" :key="v.n" :class="v.tipo">
            <div class="fila separar">
              <strong>{{ vn(v.n) }} · {{ TIPOS_VERSION[v.tipo] || v.tipo }}</strong>
              <span class="secundario pequeno">{{ fecha(v.fecha) }} · {{ v.usuario }}</span>
            </div>
            <div class="secundario pequeno">
              {{ v.nombre_original }} · <span class="mono" :title="v.sha256">{{ v.sha256.slice(0,12) }}…</span>
              <span v-if="v.deriva_de"> · deriva de {{ vn(v.deriva_de) }}</span>
            </div>
            <div v-if="v.nota" class="pequeno">{{ v.nota }}</div>
            <div class="fila" style="margin-top:6px">
              <a class="boton chico contorno" :href="'/api/expedientes/' + e.id + '/versiones/' + v.n + '/archivo'">Descargar</a>
              <button class="boton chico" :disabled="!ltActivo || revisando!==null" @click="revisar(v.n)"
                      :title="ltActivo ? '' : 'LanguageTool no está en marcha'">
                {{ revisando===v.n ? 'Revisando…' : 'Revisar' }}</button>
              <button class="boton chico contorno" @click="verModelo(v.n)" title="Cómo se clasificó cada párrafo y cómo está su formato">Elementos y formato</button>
              <a v-if="revisionDe(v)" class="enlace" :href="'#/revision/' + e.id + '/' + revisionDe(v).n">Ver informe {{ rn(revisionDe(v).n) }}</a>
            </div>
          </li>
        </ol>
      </section>
      <div class="pila">
        <section class="tarjeta">
          <h2>Revisiones</h2>
          <p v-if="!e.revisiones.length" class="secundario">Todavía no se revisó ninguna versión.</p>
          <table v-else>
            <thead><tr><th>Revisión</th><th>Sobre</th><th>Generó</th><th>Política</th><th>Observaciones</th><th></th></tr></thead>
            <tbody><tr v-for="r in [...e.revisiones].reverse()" :key="r.n">
              <td>{{ rn(r.n) }}<div class="secundario pequeno">{{ fecha(r.fecha) }}</div></td>
              <td>{{ vn(r.version_revisada) }}</td><td>{{ vn(r.version_generada) }}</td><td>{{ r.politica }}</td>
              <td>{{ r.observaciones }}<div class="secundario pequeno">{{ r.por_accion.cambio }} cambios · {{ r.por_accion.comentario }} coment.</div></td>
              <td><a class="boton chico contorno" :href="'#/revision/' + e.id + '/' + r.n">Informe</a></td>
            </tr></tbody>
          </table>
        </section>
        <section class="tarjeta">
          <h2>Comparar versiones</h2>
          <p class="secundario pequeno">Muestra qué cambió entre dos versiones (por ejemplo, el original y la corrección manual)
            y propone reglas candidatas a partir de los cambios que se repiten. Se procesa en esta computadora.</p>
          <div class="fila">
            <select v-model="comp.a"><option v-for="v in e.versiones" :key="v.n" :value="v.n">{{ vn(v.n) }} · {{ TIPOS_VERSION[v.tipo] || v.tipo }}</option></select>
            <span>→</span>
            <select v-model="comp.b"><option v-for="v in e.versiones" :key="v.n" :value="v.n">{{ vn(v.n) }} · {{ TIPOS_VERSION[v.tipo] || v.tipo }}</option></select>
            <button class="boton chico" @click="comparar">Comparar</button>
          </div>
          <p v-if="comparaciones.length" class="pequeno">Anteriores:
            <button v-for="c in comparaciones" :key="c.n" class="enlace pequeno" @click="abrirComparacion(c.n)">
              {{ vn(c.version_a) }}→{{ vn(c.version_b) }} ({{ c.resumen.cambios }}) </button></p>
        </section>
        <section class="tarjeta">
          <h2>Subir nueva versión</h2>
          <p class="secundario pequeno">Por ejemplo, la copia con los cambios aceptados en Word o una corrección manual. Se guarda como versión nueva, sin reemplazar ninguna.</p>
          <div class="pila">
            <input type="file" accept=".docx" @change="nueva.archivo = $event.target.files[0]">
            <label class="fila">Deriva de
              <select v-model="nueva.deriva_de"><option v-for="v in e.versiones" :key="v.n" :value="v.n">{{ vn(v.n) }} · {{ TIPOS_VERSION[v.tipo] || v.tipo }}</option></select>
            </label>
            <input type="text" v-model="nueva.nota" placeholder="Nota (opcional): qué cambió" style="width:100%">
            <button class="boton" @click="subirVersion">Guardar versión</button>
          </div>
        </section>
      </div>
    </div>

    <section v-if="modeloDe" id="panel-modelo" class="tarjeta" style="margin-top:20px">
      <div class="fila separar"><h2>Elementos y formato de {{ vn(modeloDe) }}</h2>
        <button class="enlace" @click="modeloDe=null">Cerrar</button></div>
      <p v-if="!modelo" class="cargando">Analizando…</p>
      <template v-else>
        <p class="secundario pequeno">Cada párrafo se clasifica por su estilo de Word o, si no tiene, por heurísticas. Lo de certeza
          <strong>baja</strong> no recibe cambios de formato. Las propiedades «sin definir» en el perfil no se verifican.</p>
        <div class="rejilla dos">
          <div>
            <h3>Formato frente al perfil</h3>
            <table><thead><tr><th></th><th>Aspecto</th><th>Encontrado</th><th>Esperado</th><th></th></tr></thead>
              <tbody><tr v-for="f in modelo.formato" :key="f.aspecto">
                <td><input v-if="f.aplicable && !f.ok" type="checkbox" :value="f.elemento + '|' + f.propiedad" v-model="seleccion"
                     :aria-label="'Aplicar ' + f.aspecto"></td>
                <td>{{ f.aspecto }}<div v-if="f.parrafos" class="secundario pequeno">{{ f.parrafos }} párrafos</div></td>
                <td class="pequeno">{{ f.encontrado }}</td><td class="pequeno">{{ f.esperado }}</td>
                <td :class="f.ok ? 'ok' : 'mal'">{{ f.ok ? '✔' : '✘' }}</td></tr></tbody></table>
            <p class="fila" style="margin-top:12px">
              <button class="boton" :disabled="aplicando || !seleccion.length" @click="aplicarFormato">
                {{ aplicando ? 'Aplicando…' : 'Aplicar lo marcado en una versión nueva' }}</button>
              <span class="secundario pequeno">Solo cambia propiedades de párrafo, fuente y tamaño: conserva cursivas, negritas,
                superíndices y enlaces. Se comprueba que el texto quede idéntico.</span></p>
          </div>
          <div>
            <h3>Clasificación de los párrafos</h3>
            <p class="pequeno"><span v-for="(c, t) in modelo.resumen" :key="t" class="insignia gris" style="margin:2px">
              {{ TIPOS_ELEMENTO[t] || t }}: {{ Object.values(c).reduce((a, b) => a + b, 0) }}</span></p>
            <div style="max-height:420px;overflow:auto">
              <table><tbody><tr v-for="x in modelo.elementos" :key="x.n">
                <td class="pequeno">{{ x.n }}</td>
                <td><span class="insignia" :class="{gris: x.certeza==='alta', celeste: x.certeza==='media', ocre: x.certeza==='baja'}">
                  {{ TIPOS_ELEMENTO[x.tipo] || x.tipo }}</span><div class="secundario pequeno">{{ x.certeza }} · {{ x.motivo }}</div></td>
                <td class="pequeno">{{ x.inicio }}</td></tr></tbody></table>
            </div>
          </div>
        </div>
      </template>
    </section>

    <section v-if="comparacion" class="tarjeta" style="margin-top:20px">
      <div class="fila separar"><h2>Comparación {{ vn(comparacion.version_a) }} → {{ vn(comparacion.version_b) }}</h2>
        <button class="enlace" @click="comparacion=null">Cerrar</button></div>
      <p class="aviso pequeno">Contiene fragmentos del artículo: queda solo en esta computadora.</p>
      <div class="cifras" style="margin:12px 0">
        <div class="cifra"><div class="n">{{ comparacion.resumen.cambios }}</div><div class="t">cambios</div></div>
        <div class="cifra"><div class="n">{{ comparacion.resumen.sistematizables }}</div><div class="t">sistematizables</div></div>
        <div v-for="(n, t) in comparacion.resumen.por_tipo" :key="t" class="cifra"><div class="n">{{ n }}</div><div class="t">{{ TIPOS_CAMBIO[t] || t }}</div></div>
      </div>
      <div class="rejilla dos">
        <div>
          <h3>Patrones</h3>
          <p class="secundario pequeno">«Candidata» = se repite y se corrigió casi siempre que apareció. Nada se activa solo:
            podés convertirla en una regla de la hoja de estilo (como comentario) y probarla antes de guardarla.</p>
          <p v-if="!comparacion.patrones.length" class="secundario">No hay cambios pequeños sistematizables.</p>
          <table v-else><thead><tr><th>Antes → después</th><th>Veces</th><th>Aplicación</th><th></th></tr></thead>
            <tbody><tr v-for="p in comparacion.patrones.slice(0, 40)" :key="p.antes + p.despues">
              <td><span class="mono">{{ p.antes }}</span> → <span class="mono">{{ p.despues || '(nada)' }}</span>
                <div class="secundario pequeno">{{ TIPOS_CAMBIO[p.tipo] }}</div></td>
              <td>{{ p.frecuencia }}</td><td>{{ p.aplicacion === null ? '—' : Math.round(p.aplicacion * 100) + ' %' }}</td>
              <td><span v-if="p.candidata" class="insignia ocre">candidata</span>
                <button class="boton chico contorno" @click="crearRegla(p)">Crear regla</button></td></tr></tbody></table>
        </div>
        <div>
          <h3>Cambios</h3>
          <div style="max-height:480px;overflow:auto"><table><tbody>
            <tr v-for="(c, i) in comparacion.cambios.slice(0, limiteCambios)" :key="i">
              <td class="pequeno">{{ c.parrafo_a || '—' }}</td>
              <td><span class="insignia gris">{{ TIPOS_CAMBIO[c.tipo] || c.tipo }}</span></td>
              <td class="pequeno"><del>{{ c.antes }}</del> <ins>{{ c.despues }}</ins></td></tr></tbody></table></div>
          <p v-if="comparacion.cambios.length > limiteCambios"><button class="boton chico contorno" @click="limiteCambios += 200">Mostrar más</button></p>
        </div>
      </div>
    </section>
  </div>`,
};

// ------------------------------------------------------------------ Revisión (informe)
const VistaRevision = {
  props: ["ruta", "estado"], emits: ["aviso"],
  setup(props, { emit }) {
    const e = ref(null), rev = ref(null), datos = ref(null), limite = ref(200), retro = ref({});
    const f = reactive({ accion: "", categoria: "", regla: "", texto: "", soloCitas: false, paquete: "" });
    const excepcion = ref(null);
    async function cargar() {
      const [id, n] = props.ruta.partes;
      try {
        e.value = await api("GET", `/api/expedientes/${id}`);
        rev.value = e.value.revisiones.find(r => r.n === Number(n));
        datos.value = await api("GET", `/api/expedientes/${id}/revisiones/${n}/observaciones`);
        datos.value.observaciones.forEach((o, i) => o._i = i);
        retro.value = await api("GET", `/api/expedientes/${id}/retro/${n}`);
      } catch (err) { emit("aviso", err.message, true); }
    }
    async function marcar(o, valor) {
      try { retro.value = await api("POST", `/api/expedientes/${e.value.id}/retro/${rev.value.n}`, { indice: o._i, valor }); }
      catch (err) { emit("aviso", err.message, true); }
    }
    function abrirExcepcion(o) {
      excepcion.value = { forma: o.fragmento, reglas: o.regla, alcance: "articulo", tipo: "no_alertar", nota: "", o };
    }
    async function guardarExcepcion() {
      const x = excepcion.value;
      try {
        await api("POST", "/api/diccionario", { forma: x.forma, reglas: x.reglas.split(",").map(s => s.trim()).filter(Boolean),
          alcance: x.alcance, tipo: x.tipo, nota: x.nota, expediente: e.value.id });
        if (x.o) await marcar(x.o, "excepcion");
        emit("aviso", "Excepción guardada: se aplica en las próximas revisiones."); excepcion.value = null;
      } catch (err) { emit("aviso", err.message, true); }
    }
    const paquetes = computed(() => [...new Set(obs.value.map(o => o.paquete || "LT-ES"))].sort());
    const obs = computed(() => datos.value ? datos.value.observaciones : []);
    const categorias = computed(() => [...new Set(obs.value.map(o => o.categoria))].sort());
    const reglas = computed(() => {
      const c = {}; obs.value.forEach(o => c[o.regla] = (c[o.regla] || 0) + 1);
      return Object.entries(c).sort((a, b) => b[1] - a[1]);
    });
    const filtradas = computed(() => obs.value.filter(o =>
      (!f.paquete || (o.paquete || "LT-ES") === f.paquete) &&
      (!f.accion || o.accion === f.accion) && (!f.categoria || o.categoria === f.categoria) &&
      (!f.regla || o.regla === f.regla) && (!f.soloCitas || o.en_cita) &&
      (!f.texto || (o.contexto + " " + o.mensaje).toLowerCase().includes(f.texto.toLowerCase()))));
    const cuenta = (a) => obs.value.filter(o => o.accion === a).length;
    watch(f, () => limite.value = 200);
    onMounted(cargar);
    return { e, rev, datos, f, obs, categorias, reglas, filtradas, cuenta, limite, partirContexto, nombreAccion,
             mostrarSugerencia, fecha, vn, rn, retro, marcar, excepcion, abrirExcepcion, guardarExcepcion, paquetes,
             nombrePaquete, RETRO, TIPOS_ELEMENTO };
  },
  template: `
  <div v-if="!rev || !datos" class="cargando">Cargando informe…</div>
  <div v-else>
    <div class="encabezado-pagina">
      <p class="etiqueta"><a href="#/documentos">Documentos</a> · <a :href="'#/expediente/' + e.id">{{ e.titulo }}</a> · Informe {{ rn(rev.n) }}</p>
      <h1>Informe de revisión</h1>
      <p class="secundario">{{ vn(rev.version_revisada) }} revisada el {{ fecha(rev.fecha) }} con {{ rev.motor }} y la política {{ rev.politica }}.
        La copia revisada es la {{ vn(rev.version_generada) }}.
        <span v-if="rev.paquetes">Paquetes: <span v-for="(v, p) in rev.paquetes" :key="p">{{ nombrePaquete(p) }} {{ v }} · </span>
          perfil de formato {{ rev.perfil_formato }}.</span></p>
      <div class="fila">
        <a class="boton" :href="'/api/expedientes/' + e.id + '/versiones/' + rev.version_generada + '/archivo'">Descargar copia revisada (.docx)</a>
        <a class="boton contorno" :href="'/api/expedientes/' + e.id + '/revisiones/' + rev.n + '/informe'" target="_blank">Informe imprimible</a>
        <a class="boton contorno" :href="'/api/expedientes/' + e.id + '/revisiones/' + rev.n + '/resumen'" target="_blank"
           title="Solo conteos por regla y acción, sin texto del artículo">Resumen sin texto</a>
      </div>
      <p class="aviso pequeno" style="margin-top:12px">Este informe, el informe imprimible y la copia revisada
        <strong>contienen fragmentos del artículo</strong>: tratalos con la misma reserva que el original.
        El <strong>resumen sin texto</strong> contiene solo conteos y es el que puede compartirse para evaluar la herramienta.</p>
    </div>
    <div class="cifras" style="margin-bottom:20px">
      <div class="cifra"><div class="n">{{ obs.length }}</div><div class="t">observaciones</div></div>
      <div class="cifra cambio"><div class="n">{{ cuenta('cambio') }}</div><div class="t">cambios controlados</div></div>
      <div class="cifra comentario"><div class="n">{{ cuenta('comentario') }}</div><div class="t">comentarios</div></div>
      <div class="cifra"><div class="n">{{ cuenta('alerta') }}</div><div class="t">alertas (solo informe)</div></div>
      <div class="cifra omitida"><div class="n">{{ cuenta('omitida') }}</div><div class="t">omitidas</div></div>
    </div>
    <div class="pestanas" role="tablist" style="margin-bottom:16px">
      <button role="tab" :class="{activa: !f.paquete}" @click="f.paquete=''">Todas</button>
      <button v-for="p in paquetes" :key="p" role="tab" :class="{activa: f.paquete===p}" @click="f.paquete=p">
        {{ nombrePaquete(p) }} ({{ obs.filter(o => (o.paquete || 'LT-ES')===p).length }})</button>
    </div>
    <div v-if="datos.avisos.length" class="aviso" style="margin-bottom:20px">
      <strong>Partes no analizadas:</strong> <span v-for="a in datos.avisos" :key="a">{{ a }} </span>
    </div>
    <div class="rejilla lateral">
      <aside class="pila">
        <section class="tarjeta">
          <h3>Filtrar</h3>
          <div class="pila">
            <input type="search" v-model="f.texto" placeholder="Buscar en contexto o mensaje" style="width:100%">
            <select v-model="f.accion" style="width:100%"><option value="">Todas las acciones</option>
              <option value="cambio">Cambio controlado</option><option value="comentario">Comentario</option>
              <option value="alerta">Alerta (solo informe)</option><option value="omitida">Omitida</option></select>
            <select v-model="f.categoria" style="width:100%"><option value="">Todas las categorías</option>
              <option v-for="c in categorias" :key="c" :value="c">{{ c }}</option></select>
            <label class="fila pequeno"><input type="checkbox" v-model="f.soloCitas"> Solo posibles citas</label>
          </div>
        </section>
        <section class="tarjeta">
          <h3>Por regla</h3>
          <table><tbody>
            <tr v-for="[r, n] in reglas" :key="r">
              <td><button class="enlace mono" @click="f.regla = f.regla===r ? '' : r" :style="f.regla===r ? 'font-weight:700' : ''">{{ r }}</button></td>
              <td>{{ n }}</td>
              <td><a class="pequeno" :href="'#/reglas?regla=' + encodeURIComponent(r)" title="Cambiar qué se hace con esta regla">ajustar</a></td>
            </tr>
          </tbody></table>
        </section>
        <section class="tarjeta">
          <h3>Formato frente al perfil</h3>
          <p class="secundario pequeno">Solo informativo. Para aplicarlo en una copia nueva: <a :href="'#/expediente/' + e.id">expediente</a> → «Elementos y formato».</p>
          <table><tbody>
            <tr v-for="x in datos.formato" :key="x.aspecto">
              <td>{{ x.aspecto }}<div class="secundario pequeno">Encontrado: {{ x.encontrado }}<br>Esperado: {{ x.esperado }}</div></td>
              <td :class="x.ok ? 'ok' : 'mal'">{{ x.ok ? '✔' : '✘' }}</td>
            </tr>
          </tbody></table>
        </section>
        <section class="tarjeta">
          <h3>Lista de control editorial</h3>
          <p class="secundario pequeno">No se verifica automáticamente: requiere lectura humana.</p>
          <ul class="pequeno">
            <li>Exactitud de las citas textuales.</li><li>Pertinencia de las fuentes.</li>
            <li>Tipo de fuente y formato completo de cada referencia.</li><li>Cursivas según el tipo de referencia.</li>
            <li>Fechas de recuperación de obras que cambian.</li><li>Permisos de reproducción de tablas y figuras.</li>
            <li>Traducciones de citas.</li><li>Coherencia entre lo citado y lo afirmado.</li>
          </ul>
        </section>
      </aside>
      <section class="tarjeta">
        <div class="fila separar"><h2>Observaciones</h2><span class="secundario">{{ filtradas.length }} de {{ obs.length }}</span></div>
        <table>
          <thead><tr><th>Párr.</th><th>Contexto</th><th>Regla</th><th>Problema y sugerencia</th><th>Acción</th><th>Valoración</th></tr></thead>
          <tbody>
            <tr v-for="(o, i) in filtradas.slice(0, limite)" :key="i">
              <td>{{ o.parrafo }}</td>
              <td><span>{{ partirContexto(o).antes }}</span><mark>{{ partirContexto(o).marca }}</mark><span>{{ partirContexto(o).despues }}</span>
                <div v-if="o.en_cita"><span class="insignia ocre">posible cita</span></div>
                <div v-if="o.zona && !o.en_cita"><span class="insignia gris">{{ o.zona }}</span></div></td>
              <td><span class="mono">{{ o.regla }}</span><div class="secundario pequeno">{{ nombrePaquete(o.paquete || 'LT-ES') }} · {{ o.categoria }}</div>
                <div v-if="o.tambien && o.tambien.length" class="secundario pequeno">también: {{ o.tambien.join(', ') }}</div>
                <div v-if="o.conflictos && o.conflictos.length" class="pequeno mal">conflicto con {{ o.conflictos.join(', ') }}</div></td>
              <td>{{ o.mensaje }}<div v-if="o.sugerencias.length" class="pequeno"><strong>Sugerencia:</strong> {{ o.sugerencias.slice(0,3).map(mostrarSugerencia).join(' / ') }}</div></td>
              <td><span class="insignia" :class="{ocre: o.accion==='cambio', celeste: o.accion==='comentario', gris: o.accion==='omitida'}">{{ nombreAccion(o.accion) }}</span>
                <div class="secundario pequeno">{{ o.motivo }}</div>
                <div v-if="o.fuente" class="secundario pequeno">Fuente: {{ o.fuente }}</div></td>
              <td><select :value="(retro[o._i] || {}).valor || ''" @change="marcar(o, $event.target.value)" aria-label="Valoración">
                  <option v-for="[v, t] in RETRO" :key="v" :value="v">{{ t }}</option></select>
                <div><button v-if="o.accion !== 'omitida'" class="enlace pequeno" @click="abrirExcepcion(o)"
                   title="Que esta forma no vuelva a marcarse con esta regla">Agregar excepción</button></div></td>
            </tr>
          </tbody>
        </table>
        <p v-if="filtradas.length > limite"><button class="boton contorno chico" @click="limite += 200">Mostrar más</button></p>
      </section>
    </div>
    <div v-if="excepcion" class="barra-cambios" role="dialog" aria-label="Agregar excepción">
      <strong>Excepción</strong>
      <input type="text" v-model="excepcion.forma" aria-label="Forma" style="max-width:180px">
      <label class="pequeno">Reglas <input type="text" v-model="excepcion.reglas" style="max-width:260px"></label>
      <select v-model="excepcion.alcance"><option value="articulo">Solo este artículo</option><option value="perfil">Todos los artículos</option></select>
      <button class="boton" @click="guardarExcepcion">Guardar</button>
      <button class="boton contorno" @click="excepcion=null">Cancelar</button>
    </div>
  </div>`,
};

// ------------------------------------------------------------------ Reglas (tablero)
const REGIONES = [["cuerpo", "Cuerpo"], ["titulos", "Títulos"], ["resumen", "Resumen"], ["tabla", "Tablas"], ["cita_bloque", "Citas en bloque"], ["referencia", "Referencias"]];
const EXCLUSIONES = [["cita_textual", "Citas entre comillas"], ["cita_bloque", "Citas en bloque"], ["referencia", "Referencias"], ["url", "Direcciones web"], ["doi", "DOI"], ["correo", "Correos"]];
const CLASES = { error_normativo: "Error normativo", sugerencia_estilo: "Sugerencia de estilo", preferencia_editorial: "Preferencia editorial", alerta_interpretacion: "Alerta de interpretación" };
const VALIDACION = { sin_validar: "sin validar", validada_pruebas: "validada con pruebas", validada_editorial: "validada por la revista" };
function reglaVacia() {
  return { grupo: "LEXICO", clave: "", nombre: "", descripcion: "", explicacion: "", formas: "", sugerencia: "", palabra_completa: true,
    ignorar_mayusculas: true, avanzada: false, patron: "", clase: "preferencia_editorial", categoria: "estilo", accion: "comentario",
    riesgo: "medio", fuente_tipo: "REVISTA", fuente_titulo: "Criterio de la revista", fuente_url: "",
    aplica: ["cuerpo", "titulos", "resumen", "tabla"], excluye: ["cita_textual", "cita_bloque", "referencia", "url", "doi", "correo"],
    incorrectos: "", correctos: "", editando: null };
}
function claveDe(texto) {
  return (texto || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toUpperCase().replace(/[^A-Z0-9]+/g, "_").replace(/^_+|_+$/g, "").slice(0, 30);
}

const VistaReglas = {
  props: ["ruta", "estado"], emits: ["aviso"],
  setup(props, { emit }) {
    const catalogo = ref(null), politica = ref(null), historial = ref([]), propias = ref([]), infoPaquetes = ref([]);
    const borrador = ref(null), original = ref(""), nota = ref("");
    const pestana = ref(props.ruta.params.pestana || "reglas"), arrastrando = ref(null), sobre = ref(null), limite = ref(60);
    const filtro = reactive({ texto: "", categoria: "", soloApagadas: false, soloSinAsignar: true, origen: "lt", clase: "", riesgo: "" });
    const resaltada = ref(props.ruta.params.regla || "");
    const form = reactive(reglaVacia()), prueba = ref(null), dups = ref(null), candidatas = ref(null), versionesPropio = ref([]);

    async function cargar() {
      try {
        [catalogo.value, politica.value, historial.value, propias.value, infoPaquetes.value] = await Promise.all([
          api("GET", "/api/catalogo"), api("GET", "/api/politica"), api("GET", "/api/politica/historial"),
          api("GET", "/api/reglas-propias"), api("GET", "/api/paquetes")]);
        const p = politica.value;
        borrador.value = JSON.parse(JSON.stringify({ reglas: p.reglas || {}, categorias: p.categorias || {},
          criterios: p.criterios || {}, por_defecto: p.por_defecto || "comentario",
          paquetes: p.paquetes || {}, zonas: p.zonas || { referencia_lt: "omitir" } }));
        original.value = JSON.stringify(borrador.value);
        if (resaltada.value) {
          if (resaltada.value.includes(".")) filtro.origen = resaltada.value.split(".")[0];
          filtro.texto = resaltada.value; filtro.soloSinAsignar = false;
          await nextTick(); document.getElementById("regla-" + resaltada.value)?.scrollIntoView({ block: "center" });
        }
        const pendiente = leerLocal("regla-nueva");
        if (pendiente) { cargarEnFormulario(pendiente, false); pestana.value = "nueva"; }
      } catch (e) { emit("aviso", e.message, true); }
    }
    const hayCambios = computed(() => borrador.value && JSON.stringify(borrador.value) !== original.value);
    const porId = computed(() => Object.fromEntries((catalogo.value?.reglas || []).map(r => [r.id, r])));
    const propiasPorId = computed(() => Object.fromEntries(propias.value.map(r => [r.id, r])));
    const catPorId = computed(() => Object.fromEntries((catalogo.value?.categorias || []).map(c => [c.id, c])));
    const accionDe = (tipo, id) => borrador.value?.[tipo]?.[id]?.accion || borrador.value?.[tipo]?.[id];
    const paqueteActivo = (pid) => {
      const b = borrador.value?.paquetes?.[pid]; if (b && "activo" in b) return b.activo;
      const i = infoPaquetes.value.find(x => x.id === pid); return i ? i.activo : true;
    };
    const descripcionDe = (id) => porId.value[id]?.descripcion || propiasPorId.value[id]?.nombre || "Regla fuera del catálogo";
    const origenes = computed(() => [["lt", "LanguageTool"], ...infoPaquetes.value.map(p => [p.id, nombrePaquete(p.id)])]);

    const catalogoFiltrado = computed(() => {
      if (!catalogo.value) return [];
      const t = filtro.texto.trim().toLowerCase();
      if (filtro.origen === "lt") return catalogo.value.reglas.filter(r =>
        (!t || r.id.toLowerCase().includes(t) || r.descripcion.toLowerCase().includes(t)) &&
        (!filtro.categoria || r.categoria === filtro.categoria) &&
        (!filtro.soloApagadas || r.apagada_por_defecto) &&
        (!filtro.soloSinAsignar || !accionDe("reglas", r.id) || r.id === resaltada.value));
      return propias.value.filter(r => r.paquete === filtro.origen && r.estado_implementacion !== "archivada" &&
        (!t || r.id.toLowerCase().includes(t) || (r.nombre + " " + r.descripcion).toLowerCase().includes(t)) &&
        (!filtro.clase || r.clase === filtro.clase) && (!filtro.riesgo || r.riesgo === filtro.riesgo) &&
        (!filtro.soloApagadas || !r.activa_por_defecto) &&
        (!filtro.soloSinAsignar || !accionDe("reglas", r.id) || r.id === resaltada.value));
    });
    const categoriasFiltradas = computed(() => (catalogo.value?.categorias || []).filter(c =>
      !filtro.soloSinAsignar || !accionDe("categorias", c.id)));
    // Cajas: política explícita + acción predeterminada de las reglas de paquetes (marcadas como tal).
    const enCaja = (tipo, accion) => {
      const salida = Object.entries(borrador.value?.[tipo] || {})
        .filter(([, v]) => (v.accion || v) === accion).map(([id, v]) => ({ id, nota: v.nota || "", predeterminada: false }));
      if (tipo === "reglas") {
        for (const r of propias.value) {
          if (borrador.value.reglas[r.id] || !r.activa_por_defecto || r.estado_implementacion !== "implementada" || !paqueteActivo(r.paquete)) continue;
          if (r.accion_predeterminada === accion) salida.push({ id: r.id, nota: "", predeterminada: true });
        }
      }
      return salida.sort((a, b) => a.id.localeCompare(b.id));
    };
    const enCajaFiltrada = (tipo, accion) => {
      if (tipo !== "reglas") return enCaja(tipo, accion);
      const t = filtro.texto.trim().toLowerCase();
      return enCaja(tipo, accion).filter(x => {
        const esLT = !x.id.includes(".");
        if (filtro.origen === "lt" ? !esLT : !x.id.startsWith(filtro.origen + ".")) return false;
        const r = porId.value[x.id] || propiasPorId.value[x.id];
        return (!t || x.id.toLowerCase().includes(t) || (r && ((r.descripcion || "") + " " + (r.nombre || "")).toLowerCase().includes(t))) &&
               (!filtro.categoria || !esLT || (r && r.categoria === filtro.categoria));
      });
    };
    const limiteCaja = reactive({ cambio: 30, comentario: 30, alerta: 30, ignorar: 30 });

    function iniciar(ev, tipo, id) {
      arrastrando.value = { tipo, id };
      ev.dataTransfer.effectAllowed = "move";
      ev.dataTransfer.setData("text/plain", JSON.stringify({ tipo, id }));
    }
    function terminar() { arrastrando.value = null; sobre.value = null; }
    function asignar(tipo, id, accion) {
      const actual = borrador.value[tipo][id];
      if (!accion) delete borrador.value[tipo][id];
      else borrador.value[tipo][id] = { accion, nota: (actual && actual.nota) || "" };
    }
    function soltar(ev, accion) {
      let d = arrastrando.value;
      try { d = JSON.parse(ev.dataTransfer.getData("text/plain")); } catch (_) { /* usa el estado */ }
      sobre.value = null;
      if (!d) return;
      if (accion === "cambio" && d.id.includes(".")) {
        const r = propiasPorId.value[d.id];
        if (r && r.estado_validacion === "sin_validar") { emit("aviso", "Una regla sin validar no puede aplicarse como cambio: validala primero.", true); return; }
        if (r && r.riesgo === "alto") { emit("aviso", "Regla de riesgo alto: no se aplica como cambio.", true); return; }
      }
      asignar(d.tipo, d.id, accion);
      const destino = accion ? ACCIONES.find(a => a.id === accion).titulo : "sin política propia";
      emit("aviso", `${d.id} → ${destino}`);
      arrastrando.value = null;
    }
    const permitir = (ev, zona) => { ev.preventDefault(); sobre.value = zona; };
    function activarPaquete(pid, activo) { borrador.value.paquetes[pid] = { activo }; }

    async function guardar() {
      try {
        const p = politica.value;
        const datos = { version: 2, descripcion: p.descripcion, orden_de_prioridad: p.orden_de_prioridad,
          ...borrador.value, _nota: nota.value };
        const meta = await api("PUT", "/api/politica", datos);
        emit("aviso", `Política guardada como ${meta.version}`); nota.value = ""; await cargar();
      } catch (e) { emit("aviso", e.message, true); }
    }
    function descartar() { borrador.value = JSON.parse(original.value); }
    async function restaurar(v) {
      if (!confirm(`¿Restaurar la política ${v}? Se guardará como una versión nueva.`)) return;
      try { const m = await api("POST", `/api/politica/historial/${v}/restaurar`); emit("aviso", `Restaurada como ${m.version}`); await cargar(); }
      catch (e) { emit("aviso", e.message, true); }
    }
    const criterioTilde = computed({
      get: () => borrador.value?.criterios?.ortografia_solo_tilde?.accion || "no",
      set: (v) => { if (v === "no") delete borrador.value.criterios.ortografia_solo_tilde;
        else borrador.value.criterios.ortografia_solo_tilde = { accion: v,
          nota: "Error ortográfico cuya primera sugerencia solo agrega una tilde a una palabra en minúsculas." }; },
    });
    watch(filtro, () => { limite.value = 60; Object.keys(limiteCaja).forEach(k => limiteCaja[k] = 30); });
    async function restablecer() {
      if (!confirm("¿Restablecer la política por defecto? Se guarda como una versión nueva; las anteriores quedan en el historial.")) return;
      try { const m = await api("POST", "/api/politica/restablecer"); emit("aviso", `Política por defecto restablecida como ${m.version}`); await cargar(); }
      catch (e) { emit("aviso", e.message, true); }
    }

    // --- hoja de estilo: formulario de regla simple (y avanzada)
    const lineas = (s) => (s || "").split("\n").map(x => x.trim()).filter(Boolean);
    const idForm = computed(() => form.editando || `RE-ESTILO.${form.grupo}.${claveDe(form.clave || lineas(form.formas)[0] || form.nombre) || "REGLA"}`);
    function reglaDeFormulario() {
      const deteccion = form.avanzada ? { tipo: "regex", patron: form.patron, ignorar_mayusculas: form.ignorar_mayusculas }
        : { tipo: "palabra", formas: lineas(form.formas), palabra_completa: form.palabra_completa, ignorar_mayusculas: form.ignorar_mayusculas };
      const r = { id: idForm.value, nombre: form.nombre || lineas(form.formas)[0] || idForm.value,
        descripcion: form.descripcion || (form.sugerencia ? `Se prefiere «${form.sugerencia}».` : "Criterio de la revista."),
        explicacion: form.explicacion, clase: form.clase, categoria: form.categoria, riesgo: form.riesgo,
        accion_predeterminada: form.accion, deteccion, zonas: { aplica: form.aplica, excluye: form.excluye },
        fuente: { tipo: form.fuente_tipo, titulo: form.fuente_titulo, url: form.fuente_url },
        ejemplos: { incorrectos: lineas(form.incorrectos), correctos: lineas(form.correctos) } };
      if (form.sugerencia !== "") r.sugerencia = form.sugerencia;
      return r;
    }
    function cargarEnFormulario(r, editar = true) {
      Object.assign(form, reglaVacia());
      const d = r.deteccion || {};
      const partes = r.id.split(".");
      Object.assign(form, { grupo: partes[1] || "LEXICO", clave: partes.slice(2).join("_"), nombre: r.nombre || "",
        descripcion: r.descripcion || "", explicacion: r.explicacion || "", sugerencia: r.sugerencia ?? "",
        formas: (d.formas || []).join("\n"), avanzada: d.tipo === "regex", patron: d.patron || "",
        palabra_completa: d.palabra_completa !== false, ignorar_mayusculas: d.ignorar_mayusculas !== false,
        clase: r.clase || "preferencia_editorial", categoria: r.categoria || "estilo", riesgo: r.riesgo || "medio",
        accion: r.accion_predeterminada || "comentario", fuente_tipo: r.fuente?.tipo || "REVISTA",
        fuente_titulo: r.fuente?.titulo || "", fuente_url: r.fuente?.url || "",
        aplica: r.zonas?.aplica || form.aplica, excluye: r.zonas?.excluye || form.excluye,
        incorrectos: (r.ejemplos?.incorrectos || []).join("\n"), correctos: (r.ejemplos?.correctos || []).join("\n"),
        editando: editar ? r.id : null });
      prueba.value = null; pestana.value = "nueva";
    }
    async function probar() {
      try { prueba.value = await api("POST", "/api/reglas-propias/probar", reglaDeFormulario()); }
      catch (e) { prueba.value = { ok: false, error: e.message, resultados: [] }; }
    }
    async function guardarRegla() {
      try {
        const r = await api("POST", "/api/reglas-propias", reglaDeFormulario());
        emit("aviso", `Regla ${r.id} guardada (versión ${r.version}). Se aplica en la próxima revisión.`);
        Object.assign(form, reglaVacia()); prueba.value = null; await cargar(); pestana.value = "estilo";
      } catch (e) { emit("aviso", e.message, true); }
    }
    let temporizador = null;
    watch(() => form.formas, () => {
      clearTimeout(temporizador);
      temporizador = setTimeout(async () => {
        const f = lineas(form.formas); if (!f.length) { dups.value = null; return; }
        try { dups.value = await api("POST", "/api/reglas-propias/duplicados", { formas: f }); } catch (_) { dups.value = null; }
      }, 600);
    });
    watch(form, () => { if (prueba.value && prueba.value.ok) prueba.value = { ...prueba.value, ok: false, desactualizada: true }; }, { deep: true });
    async function cambiarEstado(r, estado) {
      try { await api("POST", `/api/reglas-propias/${encodeURIComponent(r.id)}/estado`, { estado }); await cargar(); emit("aviso", `${r.id}: ${estado}`); }
      catch (e) { emit("aviso", e.message, true); }
    }
    function duplicar(r) { cargarEnFormulario({ ...r, id: r.id + "_COPIA" }, false); form.clave = (form.clave || "") + "_COPIA"; }
    const estilo = computed(() => propias.value.filter(r => r.paquete === "RE-ESTILO"));
    async function cargarCandidatas() {
      try { candidatas.value = await api("GET", "/api/candidatas"); } catch (e) { emit("aviso", e.message, true); }
    }
    async function desdeCandidata(p) {
      try { cargarEnFormulario(await api("POST", "/api/candidatas/regla", p), false); }
      catch (e) { emit("aviso", e.message, true); }
    }
    watch(pestana, async (v) => {
      if (v === "candidatas" && candidatas.value === null) await cargarCandidatas();
      if (v === "estilo") { try { versionesPropio.value = await api("GET", "/api/paquetes/RE-ESTILO/versiones"); } catch (_) { /* nada */ } }
    });
    window.addEventListener("beforeunload", (ev) => { if (hayCambios.value) { ev.preventDefault(); ev.returnValue = ""; } });
    onMounted(cargar);
    return { catalogo, politica, historial, borrador, nota, pestana, arrastrando, sobre, limite, filtro, resaltada, propias, infoPaquetes,
      hayCambios, porId, propiasPorId, catPorId, catalogoFiltrado, categoriasFiltradas, enCaja, enCajaFiltrada, limiteCaja, accionDe,
      iniciar, terminar, asignar, soltar, permitir, guardar, descartar, restaurar, restablecer, criterioTilde, ACCIONES, origenes,
      fecha, nombreAccion, nombrePaquete, descripcionDe, paqueteActivo, activarPaquete, CLASES, VALIDACION, REGIONES, EXCLUSIONES,
      form, idForm, prueba, dups, probar, guardarRegla, cargarEnFormulario, cambiarEstado, duplicar, estilo, candidatas,
      cargarCandidatas, desdeCandidata, versionesPropio, reglaVacia, mostrarSugerencia };
  },
  template: `
  <div v-if="!borrador || !catalogo" class="cargando">Cargando reglas…</div>
  <div v-else>
    <div class="encabezado-pagina">
      <p class="etiqueta">Reglas editoriales · política {{ politica._meta.version }}</p>
      <h1>Qué hacer con cada regla</h1>
      <p class="bajada">Arrastrá reglas hacia una caja para decidir cómo se resuelven: de LanguageTool o de los paquetes
        (APA 7, RAE, Fundéu, formato y la hoja de estilo de la revista).</p>
      <p class="secundario">Las reglas nuevas de los paquetes empiezan como comentario o alerta. Las posibles citas nunca se modifican.</p>
    </div>
    <div class="pestanas" role="tablist">
      <button role="tab" :class="{activa: pestana==='reglas'}" @click="pestana='reglas'">Reglas</button>
      <button role="tab" :class="{activa: pestana==='categorias'}" @click="pestana='categorias'">Categorías de LanguageTool</button>
      <button role="tab" :class="{activa: pestana==='paquetes'}" @click="pestana='paquetes'">Paquetes</button>
      <button role="tab" :class="{activa: pestana==='estilo'}" @click="pestana='estilo'">Hoja de estilo</button>
      <button role="tab" :class="{activa: pestana==='nueva'}" @click="pestana='nueva'">{{ form.editando ? 'Editar regla' : 'Nueva regla' }}</button>
      <button role="tab" :class="{activa: pestana==='candidatas'}" @click="pestana='candidatas'">Candidatas</button>
      <button role="tab" :class="{activa: pestana==='general'}" @click="pestana='general'">Criterios generales</button>
      <button role="tab" :class="{activa: pestana==='historial'}" @click="pestana='historial'">Historial</button>
    </div>

    <div v-if="pestana==='reglas' || pestana==='categorias'" class="rejilla lateral">
      <section class="panel catalogo-zona" :class="{sobre: sobre==='catalogo'}"
               @dragover="permitir($event, 'catalogo')" @dragleave="sobre=null" @drop.prevent="soltar($event, null)">
        <h3>{{ pestana==='reglas' ? 'Catálogo' : 'Categorías' }}</h3>
        <p class="secundario pequeno">Soltá aquí una regla para quitarle la política propia (vuelve a su acción predeterminada).</p>
        <div class="pila" style="margin-bottom:12px">
          <select v-if="pestana==='reglas'" v-model="filtro.origen" style="width:100%" aria-label="Origen de las reglas">
            <option v-for="[id, n] in origenes" :key="id" :value="id">{{ n }}</option></select>
          <input v-if="pestana==='reglas'" type="search" v-model="filtro.texto" placeholder="Buscar por nombre o descripción" style="width:100%">
          <select v-if="pestana==='reglas' && filtro.origen==='lt'" v-model="filtro.categoria" style="width:100%">
            <option value="">Todas las categorías</option>
            <option v-for="c in catalogo.categorias" :key="c.id" :value="c.id">{{ c.nombre }} ({{ c.reglas }})</option>
          </select>
          <template v-if="pestana==='reglas' && filtro.origen!=='lt'">
            <select v-model="filtro.clase" style="width:100%"><option value="">Todas las clases</option>
              <option v-for="(n, k) in CLASES" :key="k" :value="k">{{ n }}</option></select>
            <select v-model="filtro.riesgo" style="width:100%"><option value="">Cualquier riesgo</option>
              <option value="bajo">Riesgo bajo</option><option value="medio">Riesgo medio</option><option value="alto">Riesgo alto</option></select>
            <p v-if="!paqueteActivo(filtro.origen)" class="aviso pequeno">Este paquete está desactivado (pestaña «Paquetes»).</p>
          </template>
          <label v-if="pestana==='reglas'" class="fila pequeno"><input type="checkbox" v-model="filtro.soloApagadas"> Solo las apagadas por defecto</label>
          <label class="fila pequeno"><input type="checkbox" v-model="filtro.soloSinAsignar"> Ocultar las que tienen política propia</label>
        </div>
        <div class="catalogo">
          <template v-if="pestana==='reglas' && filtro.origen==='lt'">
            <div v-for="r in catalogoFiltrado.slice(0, limite)" :key="r.id" :id="'regla-' + r.id" class="chip" draggable="true"
                 :class="{arrastrando: arrastrando && arrastrando.id===r.id, resaltada: r.id===resaltada}"
                 @dragstart="iniciar($event, 'reglas', r.id)" @dragend="terminar" tabindex="0">
              <div class="id">{{ r.id }}</div>
              <div class="desc">{{ r.descripcion }}</div>
              <div class="meta">
                <span class="insignia gris">{{ r.categoria_nombre }}</span>
                <span v-if="r.apagada_por_defecto" class="insignia ocre" title="Viene apagada; al ponerla en una caja se activa">apagada por defecto</span>
                <span v-if="r.texto_completo" class="insignia celeste">texto completo</span>
                <span v-if="accionDe('reglas', r.id)" class="insignia azul">{{ nombreAccion(accionDe('reglas', r.id)) }}</span>
              </div>
              <div class="acciones">
                <select aria-label="Mover a" @change="asignar('reglas', r.id, $event.target.value); $event.target.value=''">
                  <option value="">Mover a…</option><option v-for="a in ACCIONES" :key="a.id" :value="a.id">{{ a.titulo }}</option>
                </select>
              </div>
            </div>
          </template>
          <template v-else-if="pestana==='reglas'">
            <div v-for="r in catalogoFiltrado.slice(0, limite)" :key="r.id" :id="'regla-' + r.id" class="chip" draggable="true"
                 :class="{arrastrando: arrastrando && arrastrando.id===r.id, resaltada: r.id===resaltada}"
                 @dragstart="iniciar($event, 'reglas', r.id)" @dragend="terminar" tabindex="0">
              <div class="id">{{ r.id }}</div>
              <div class="desc"><strong>{{ r.nombre }}.</strong> {{ r.descripcion }}</div>
              <div class="meta">
                <span class="insignia gris">{{ CLASES[r.clase] || r.clase }}</span>
                <span class="insignia" :class="{ocre: r.riesgo==='alto', celeste: r.riesgo==='medio', gris: r.riesgo==='bajo'}">riesgo {{ r.riesgo }}</span>
                <span v-if="!r.activa_por_defecto" class="insignia ocre">apagada por defecto</span>
                <span v-if="r.fuente && r.fuente.verificada===false" class="insignia ocre" title="La fuente no se pudo verificar">fuente pendiente</span>
                <span class="insignia gris">{{ VALIDACION[r.estado_validacion] }}</span>
                <span v-if="accionDe('reglas', r.id)" class="insignia azul">{{ nombreAccion(accionDe('reglas', r.id)) }}</span>
                <span v-else-if="r.activa_por_defecto" class="insignia gris">predeterminada: {{ nombreAccion(r.accion_predeterminada) }}</span>
              </div>
              <div v-if="r.fuente && r.fuente.url" class="pequeno"><a :href="r.fuente.url" target="_blank" rel="noopener">Fuente</a>
                <span class="secundario"> (se abre en internet)</span></div>
              <div class="acciones">
                <select aria-label="Mover a" @change="asignar('reglas', r.id, $event.target.value); $event.target.value=''">
                  <option value="">Mover a…</option><option v-for="a in ACCIONES" :key="a.id" :value="a.id">{{ a.titulo }}</option>
                </select>
              </div>
            </div>
          </template>
          <template v-if="pestana==='reglas'">
            <p v-if="catalogoFiltrado.length > limite"><button class="boton chico contorno" @click="limite += 60">Mostrar más ({{ catalogoFiltrado.length - limite }})</button></p>
            <p v-if="!catalogoFiltrado.length" class="secundario">No hay reglas con esos filtros.</p>
          </template>
          <template v-else>
            <div v-for="c in categoriasFiltradas" :key="c.id" class="chip" draggable="true"
                 @dragstart="iniciar($event, 'categorias', c.id)" @dragend="terminar" tabindex="0">
              <div class="desc"><strong>{{ c.nombre }}</strong></div>
              <div class="meta"><span class="id">{{ c.id }}</span><span class="insignia gris">{{ c.reglas }} reglas</span>
                <span v-if="accionDe('categorias', c.id)" class="insignia azul">{{ nombreAccion(accionDe('categorias', c.id)) }}</span></div>
              <div class="acciones"><select aria-label="Mover a" @change="asignar('categorias', c.id, $event.target.value); $event.target.value=''">
                <option value="">Mover a…</option><option v-for="a in ACCIONES" :key="a.id" :value="a.id">{{ a.titulo }}</option></select></div>
            </div>
          </template>
        </div>
      </section>
      <section class="cajas cuatro">
        <div v-for="a in ACCIONES" :key="a.id" class="caja" :class="[a.id, {sobre: sobre===a.id}]"
             @dragover="permitir($event, a.id)" @dragleave="sobre=null" @drop.prevent="soltar($event, a.id)"
             :aria-label="a.titulo" role="list">
          <h3>{{ a.titulo }} <span class="insignia">{{ enCajaFiltrada(pestana, a.id).length }}</span></h3>
          <p class="secundario pequeno">{{ a.ayuda }}</p>
          <div v-if="!enCajaFiltrada(pestana, a.id).length" class="vacia">Soltá aquí</div>
          <div v-for="x in enCajaFiltrada(pestana, a.id).slice(0, limiteCaja[a.id])" :key="x.id" class="chip" draggable="true" role="listitem"
               :class="{resaltada: x.id===resaltada}" @dragstart="iniciar($event, pestana, x.id)" @dragend="terminar" tabindex="0">
            <div class="id">{{ x.id }}<span v-if="x.predeterminada" class="insignia gris" style="margin-left:6px" title="Acción predeterminada de la regla">predeterminada</span></div>
            <div class="desc">{{ pestana==='reglas' ? descripcionDe(x.id) : (catPorId[x.id]?.nombre || x.id) }}</div>
            <div class="acciones">
              <select aria-label="Mover a" @change="asignar(pestana, x.id, $event.target.value === '-' ? null : $event.target.value); $event.target.value=''">
                <option value="">Mover a…</option>
                <option v-for="b in ACCIONES.filter(b => b.id !== a.id)" :key="b.id" :value="b.id">{{ b.titulo }}</option>
                <option v-if="!x.predeterminada" value="-">Quitar política propia</option>
              </select>
            </div>
            <input v-if="!x.predeterminada" type="text" class="pequeno" style="width:100%;margin-top:6px" placeholder="Nota (opcional)"
                   v-model="borrador[pestana][x.id].nota">
          </div>
          <p v-if="enCajaFiltrada(pestana, a.id).length > limiteCaja[a.id]" style="margin-top:10px">
            <button class="boton chico contorno" @click="limiteCaja[a.id] += 60">
              Mostrar más ({{ enCajaFiltrada(pestana, a.id).length - limiteCaja[a.id] }})</button></p>
        </div>
      </section>
    </div>

    <section v-else-if="pestana==='paquetes'" class="pila" style="max-width:880px">
      <p class="secundario">Activá o desactivá paquetes enteros. Se guarda con la política (abajo, «Guardar como versión nueva»).</p>
      <div v-for="p in infoPaquetes" :key="p.id" class="tarjeta">
        <div class="fila separar">
          <h3 style="margin:0">{{ p.nombre }} <span class="secundario pequeno">{{ p.id }} · v{{ p.version }} · {{ p.reglas }} reglas</span></h3>
          <label class="fila"><input type="checkbox" :checked="paqueteActivo(p.id)" @change="activarPaquete(p.id, $event.target.checked)"> Activo</label>
        </div>
        <p class="secundario pequeno" style="margin:6px 0 0">{{ p.descripcion }}
          <span v-if="p.solo_lectura"> Incluido con el programa (solo lectura).</span>
          <span v-else> Editable en «Hoja de estilo».</span></p>
        <p v-if="p.id==='FUNDEU'" class="aviso pequeno">Sus fuentes no se pudieron verificar (el sitio de FundéuRAE bloquea el acceso
          automatizado). Revisalas antes de activarlo.</p>
      </div>
    </section>

    <section v-else-if="pestana==='estilo'" class="tarjeta">
      <div class="fila separar"><h2>Hoja de estilo de la revista (RE-ESTILO)</h2>
        <button class="boton chico" @click="Object.assign(form, reglaVacia()); pestana='nueva'">+ Nueva regla</button></div>
      <p class="secundario pequeno">Criterios propios, editables sin programar. Cada guardado crea una versión del paquete y de la regla.
        Archivar no borra: se puede restaurar.</p>
      <p v-if="!estilo.length" class="secundario">Todavía no hay reglas propias.</p>
      <table v-else><thead><tr><th>Regla</th><th>Detecta</th><th>Acción</th><th>Estado</th><th></th></tr></thead>
        <tbody><tr v-for="r in estilo" :key="r.id" :class="{secundario: r.estado_implementacion==='archivada'}">
          <td><strong>{{ r.nombre }}</strong><div class="mono pequeno">{{ r.id }} · v{{ r.version }}</div></td>
          <td class="pequeno">{{ r.deteccion.tipo==='palabra' ? r.deteccion.formas.join(' · ') : r.deteccion.patron }}
            <span v-if="r.sugerencia !== undefined && r.sugerencia !== null"> → {{ mostrarSugerencia(r.sugerencia) }}</span></td>
          <td>{{ nombreAccion(r.accion_efectiva || '—') }}</td>
          <td class="pequeno">{{ r.estado_implementacion }} · {{ VALIDACION[r.estado_validacion] }}</td>
          <td class="fila">
            <button class="boton chico contorno" @click="cargarEnFormulario(r)">Editar</button>
            <button class="boton chico contorno" @click="duplicar(r)">Duplicar</button>
            <button v-if="r.estado_implementacion!=='archivada'" class="enlace pequeno" @click="cambiarEstado(r, 'archivada')">Archivar</button>
            <button v-else class="enlace pequeno" @click="cambiarEstado(r, 'implementada')">Restaurar</button>
            <details class="pequeno"><summary>Historial</summary>
              <div v-for="h in r.historial || []" :key="h.version">v{{ h.version }} · {{ fecha(h.fecha) }} · {{ h.nota }}</div></details>
          </td></tr></tbody></table>
      <h3 style="margin-top:20px">Versiones del paquete</h3>
      <table><tbody><tr v-for="v in versionesPropio" :key="v.version_guardada">
        <td>{{ v.version_guardada }}</td><td>{{ fecha(v.fecha) }}</td><td>{{ v.nota }}</td><td>{{ v.reglas }} reglas</td></tr></tbody></table>
    </section>

    <section v-else-if="pestana==='nueva'" class="rejilla dos">
      <div class="tarjeta pila">
        <h2>{{ form.editando ? 'Editar ' + form.editando : 'Nueva regla de la hoja de estilo' }}</h2>
        <label class="pila"><strong>1. Qué detectar</strong>
          <textarea v-if="!form.avanzada" v-model="form.formas" rows="3" placeholder="Una forma por línea, p. ej.:&#10;socio-ecológico&#10;socio ecológico"></textarea>
          <input v-else type="text" v-model="form.patron" class="mono" placeholder="Expresión regular (opción avanzada)">
          <span class="fila pequeno">
            <label class="fila"><input type="checkbox" v-model="form.palabra_completa" :disabled="form.avanzada"> Palabra completa</label>
            <label class="fila"><input type="checkbox" v-model="form.ignorar_mayusculas"> Ignorar mayúsculas y minúsculas</label>
            <label class="fila"><input type="checkbox" v-model="form.avanzada"> Opción avanzada: expresión regular</label>
          </span>
        </label>
        <div v-if="dups && (dups.propias.length || dups.languagetool.length)" class="aviso pequeno">
          <strong>Posibles duplicados:</strong>
          <span v-for="d in dups.propias" :key="d.id + d.forma"> {{ d.id }} («{{ d.forma }}»)</span>
          <span v-for="d in dups.languagetool" :key="d.id"> LanguageTool ya marca esa forma con {{ d.id }}.</span>
        </div>
        <label class="pila"><strong>2. Qué sugerir (opcional)</strong><input type="text" v-model="form.sugerencia" placeholder="p. ej., socioecológico"></label>
        <label class="pila"><strong>3. Nombre e identificador</strong>
          <input type="text" v-model="form.nombre" placeholder="Nombre para mostrar">
          <span class="fila pequeno">RE-ESTILO.
            <select v-model="form.grupo" :disabled="!!form.editando"><option>LEXICO</option><option>ORTOGRAFIA</option><option>ORTOTIPOGRAFIA</option>
              <option>ESTILO</option><option>TERMINOLOGIA</option><option>OBSERVADO</option></select>.
            <input type="text" v-model="form.clave" :disabled="!!form.editando" placeholder="(automático)" style="max-width:220px">
          </span>
          <span class="mono pequeno">{{ idForm }}</span></label>
        <div class="fila">
          <label class="pila"><strong>Clase</strong><select v-model="form.clase"><option v-for="(n, k) in CLASES" :key="k" :value="k">{{ n }}</option></select></label>
          <label class="pila"><strong>Acción inicial</strong><select v-model="form.accion">
            <option value="comentario">Comentario</option><option value="alerta">Alerta (solo informe)</option></select></label>
          <label class="pila"><strong>Riesgo</strong><select v-model="form.riesgo"><option>bajo</option><option>medio</option><option>alto</option></select></label>
          <label class="pila"><strong>Categoría</strong><input type="text" v-model="form.categoria" style="max-width:140px"></label>
        </div>
        <p class="secundario pequeno">«Cambio» no está disponible al crearla: se decide en el tablero, después de probarla.</p>
        <label class="pila"><strong>4. Explicación para quien corrige</strong>
          <input type="text" v-model="form.descripcion" placeholder="Qué dice el criterio">
          <input type="text" v-model="form.explicacion" placeholder="Más detalle (opcional)"></label>
        <label class="pila"><strong>5. Fuente (opcional)</strong>
          <span class="fila"><select v-model="form.fuente_tipo"><option>REVISTA</option><option>RAE</option><option>FUNDEU</option><option>APA</option><option>OTRA</option></select>
            <input type="text" v-model="form.fuente_titulo" placeholder="Norma, documento o «criterio de la revista»"></span>
          <input type="text" v-model="form.fuente_url" placeholder="Enlace (opcional)"></label>
        <div class="pila"><strong>6. Dónde aplica</strong>
          <span class="fila pequeno"><label v-for="[k, n] in REGIONES" :key="k" class="fila"><input type="checkbox" :value="k" v-model="form.aplica"> {{ n }}</label></span>
          <strong>Dónde no</strong>
          <span class="fila pequeno"><label v-for="[k, n] in EXCLUSIONES" :key="k" class="fila"><input type="checkbox" :value="k" v-model="form.excluye"> {{ n }}</label></span>
        </div>
      </div>
      <div class="tarjeta pila">
        <h2>7. Ejemplos de prueba</h2>
        <p class="secundario pequeno">Frases inventadas, una por línea. No se puede guardar si no dan el resultado esperado.</p>
        <label class="pila"><strong>Deben generar la observación</strong><textarea v-model="form.incorrectos" rows="4" placeholder="Un enfoque socio-ecológico."></textarea></label>
        <label class="pila"><strong>No deben generarla</strong><textarea v-model="form.correctos" rows="3" placeholder="Un enfoque socioecológico."></textarea></label>
        <p class="fila"><button class="boton contorno" @click="probar">Probar</button>
          <button class="boton" :disabled="!prueba || !prueba.ok" @click="guardarRegla">Guardar regla</button>
          <button v-if="form.editando" class="enlace" @click="Object.assign(form, reglaVacia())">Cancelar edición</button></p>
        <div v-if="prueba">
          <p v-if="prueba.error" class="aviso error pequeno">{{ prueba.error }}</p>
          <p v-else-if="prueba.desactualizada" class="aviso pequeno">Cambiaste la regla: volvé a probarla.</p>
          <p v-else :class="prueba.ok ? 'ok' : 'mal'">{{ prueba.ok ? 'Todos los ejemplos dan el resultado esperado.' : 'Hay ejemplos que fallan.' }}</p>
          <table v-if="prueba.resultados.length"><tbody><tr v-for="(r, i) in prueba.resultados" :key="i">
            <td :class="r.ok ? 'ok' : 'mal'">{{ r.ok ? '✔' : '✘' }}</td><td class="pequeno">{{ r.texto }}</td>
            <td class="pequeno">{{ r.esperado==='si' ? 'debe marcar' : 'no debe marcar' }} · {{ r.detecciones }} detección(es)</td></tr></tbody></table>
        </div>
      </div>
    </section>

    <section v-else-if="pestana==='candidatas'" class="tarjeta">
      <div class="fila separar"><h2>Reglas candidatas</h2><button class="boton chico contorno" @click="cargarCandidatas">Actualizar</button></div>
      <p class="secundario pequeno">Patrones «antes → después» que se repiten en las comparaciones de versiones (expediente → «Comparar versiones»).
        Ninguna se activa sola: «Crear regla» abre el formulario con ejemplos inventados, para probarla y guardarla.</p>
      <p v-if="candidatas===null" class="cargando">Buscando…</p>
      <p v-else-if="!candidatas.length" class="secundario">Todavía no hay comparaciones. Compará el original con la versión corregida de algún artículo.</p>
      <table v-else><thead><tr><th>Antes → después</th><th>Veces</th><th>Artículos</th><th>Aplicación</th><th></th></tr></thead>
        <tbody><tr v-for="p in candidatas.slice(0, 80)" :key="p.antes + p.despues">
          <td><span class="mono">{{ p.antes }}</span> → <span class="mono">{{ p.despues || '(nada)' }}</span></td>
          <td>{{ p.frecuencia }}</td><td>{{ p.documentos }}</td>
          <td>{{ p.aplicacion === null ? '—' : Math.round(p.aplicacion * 100) + ' %' }}</td>
          <td><span v-if="p.candidata" class="insignia ocre">candidata</span>
            <button class="boton chico contorno" @click="desdeCandidata(p)">Crear regla</button></td></tr></tbody></table>
    </section>

    <section v-else-if="pestana==='general'" class="tarjeta pila" style="max-width:720px">
      <h2>Criterios generales</h2>
      <label class="pila"><strong>Qué hacer con lo de LanguageTool que no tiene política propia ni de su categoría</strong>
        <select v-model="borrador.por_defecto"><option value="comentario">Dejar como comentario (recomendado)</option><option value="cambio">Aplicar como cambio controlado</option></select>
      </label>
      <label class="pila"><strong>Errores ortográficos donde solo falta una tilde</strong>
        <span class="secundario pequeno">Por ejemplo, «investigacion» → «investigación», en palabras en minúscula.</span>
        <select v-model="criterioTilde"><option value="cambio">Aplicar como cambio controlado</option><option value="comentario">Dejar como comentario</option><option value="no">Sin criterio especial (sigue la política de la regla)</option></select>
      </label>
      <label class="pila"><strong>Observaciones de LanguageTool dentro de la lista de referencias</strong>
        <select v-model="borrador.zonas.referencia_lt"><option value="omitir">Omitirlas (recomendado: nombres, títulos y otros idiomas)</option>
          <option value="comentario">Revisarlas igual</option></select>
      </label>
      <div class="aviso pequeno">Orden de prioridad: zona protegida y posible cita → excepciones → criterios especiales → regla → categoría → criterio general.</div>
    </section>

    <section v-else class="tarjeta">
      <h2>Historial de versiones de la política</h2>
      <div class="fila separar">
        <p class="secundario" style="margin:0">Cada vez que se guarda se crea una versión nueva. Restaurar una anterior también crea una versión nueva.</p>
        <button class="boton chico contorno" @click="restablecer"
                title="Las 4 reglas tipográficas como cambio y el resto de las reglas activas como comentario">Restablecer la política por defecto</button>
      </div>
      <table><thead><tr><th>Versión</th><th>Fecha</th><th>Usuario</th><th>Nota</th><th>Basada en</th><th></th></tr></thead>
        <tbody><tr v-for="h in historial" :key="h.version">
          <td><strong>{{ h.version }}</strong> <span v-if="h.version===politica._meta.version" class="insignia azul">vigente</span></td>
          <td>{{ fecha(h.fecha) }}</td><td>{{ h.usuario }}</td><td>{{ h.nota }}</td><td>{{ h.basada_en || '—' }}</td>
          <td><button v-if="h.version!==politica._meta.version" class="boton chico contorno" @click="restaurar(h.version)">Restaurar</button></td>
        </tr></tbody></table>
    </section>

    <div v-if="hayCambios" class="barra-cambios" role="region" aria-label="Cambios sin guardar">
      <strong>Hay cambios sin guardar</strong>
      <input type="text" v-model="nota" placeholder="Nota de la versión (qué cambiaste y por qué)">
      <button class="boton" @click="guardar">Guardar como versión nueva</button>
      <button class="boton contorno" @click="descartar">Descartar</button>
    </div>
  </div>`,
};

// ------------------------------------------------------------------ Perfiles
const PROPS_FORMATO = [["fuente", "Fuente", "texto"], ["tamano", "Tamaño (pt)", "numero"], ["alineacion", "Alineación", "alineacion"],
  ["interlineado", "Interlineado", "numero"], ["sangria_primera_cm", "Sangría 1.ª línea (cm; negativa = francesa)", "numero"],
  ["sangria_izquierda_cm", "Sangría izquierda (cm)", "numero"], ["espacio_antes_pt", "Espacio antes (pt)", "numero"],
  ["espacio_despues_pt", "Espacio después (pt)", "numero"], ["negrita", "Negrita", "bool"], ["cursiva", "Cursiva", "bool"]];
const ELEMENTOS_FORMATO = [["cuerpo", "Texto normal"], ["titulo", "Título"], ["encabezado1", "Encabezado 1"], ["encabezado2", "Encabezado 2"],
  ["encabezado3", "Encabezados 3 a 5"], ["referencia", "Referencias"], ["cita_bloque", "Citas en bloque"], ["resumen", "Resumen"],
  ["epigrafe", "Epígrafes"]];

const VistaPerfiles = {
  props: ["ruta", "estado"], emits: ["aviso"],
  setup(props, { emit }) {
    const pestana = ref(props.ruta.params.pestana || "formato");
    const perfil = ref(null), original = ref(""), historial = ref([]), nota = ref("");
    const entradas = ref([]), nueva = reactive({ forma: "", reglas: "", tipo: "no_alertar", nota: "" });
    const previa = ref(null), aImportar = ref(null), tipoImportacion = ref("");
    async function cargar() {
      try {
        perfil.value = await api("GET", "/api/perfil-formato");
        for (const [el] of ELEMENTOS_FORMATO) perfil.value.elementos[el] = perfil.value.elementos[el] || {};
        original.value = JSON.stringify(perfil.value);
        historial.value = await api("GET", "/api/perfil-formato/historial");
        entradas.value = await api("GET", "/api/diccionario");
      } catch (e) { emit("aviso", e.message, true); }
    }
    const hayCambios = computed(() => perfil.value && JSON.stringify(perfil.value) !== original.value);
    const valor = (el, k) => perfil.value.elementos[el][k];
    function fijar(el, k, tipo, v) {
      const e = perfil.value.elementos[el];
      if (v === "" || v === null || v === undefined) { e[k] = null; return; }
      e[k] = tipo === "numero" ? Number(String(v).replace(",", ".")) : tipo === "bool" ? v === "si" : v;
    }
    async function guardarPerfil() {
      try {
        const datos = JSON.parse(JSON.stringify(perfil.value));
        for (const el of Object.keys(datos.elementos)) {
          const props = Object.fromEntries(Object.entries(datos.elementos[el]).filter(([, v]) => v !== null && v !== undefined));
          if (Object.keys(props).length) datos.elementos[el] = props; else delete datos.elementos[el];
        }
        datos._nota = nota.value;
        const m = await api("PUT", "/api/perfil-formato", datos);
        emit("aviso", `Perfil guardado como ${m.version}`); nota.value = ""; await cargar();
      } catch (e) { emit("aviso", e.message, true); }
    }
    async function restaurarPerfil(v) {
      if (!confirm(`¿Restaurar el perfil ${v}? Se guarda como versión nueva.`)) return;
      try { await api("POST", `/api/perfil-formato/historial/${v}/restaurar`); await cargar(); } catch (e) { emit("aviso", e.message, true); }
    }
    async function agregarEntrada() {
      try {
        await api("POST", "/api/diccionario", { forma: nueva.forma, reglas: nueva.reglas.split(",").map(s => s.trim()).filter(Boolean),
          tipo: nueva.tipo, nota: nueva.nota, alcance: "perfil" });
        Object.assign(nueva, { forma: "", reglas: "", nota: "" }); await cargar(); emit("aviso", "Entrada agregada");
      } catch (e) { emit("aviso", e.message, true); }
    }
    async function quitarEntrada(x) {
      if (!confirm(`¿Quitar «${x.forma}»?`)) return;
      try { await api("DELETE", `/api/diccionario/${x.id}`); await cargar(); } catch (e) { emit("aviso", e.message, true); }
    }
    async function leerArchivo(ev, tipo) {
      const f = ev.target.files[0]; if (!f) return;
      try {
        aImportar.value = JSON.parse(await f.text()); tipoImportacion.value = tipo;
        previa.value = await api("POST", tipo === "paquete" ? "/api/paquetes/importar/previa" : "/api/politica/importar/previa", aImportar.value);
      } catch (e) { previa.value = { valido: false, errores: [e.message] }; }
      ev.target.value = "";
    }
    async function confirmarImportacion() {
      try {
        if (tipoImportacion.value === "paquete") await api("POST", "/api/paquetes/importar", aImportar.value);
        else await api("PUT", "/api/politica", { ...aImportar.value, _nota: "Política importada desde archivo" });
        emit("aviso", "Importado como versión nueva (la anterior queda en el historial)."); previa.value = null; aImportar.value = null;
      } catch (e) { emit("aviso", e.message, true); }
    }
    onMounted(cargar);
    return { pestana, perfil, historial, nota, hayCambios, valor, fijar, guardarPerfil, restaurarPerfil, entradas, nueva,
      agregarEntrada, quitarEntrada, leerArchivo, confirmarImportacion, previa, tipoImportacion, fecha, PROPS_FORMATO, ELEMENTOS_FORMATO,
      descartar: () => { perfil.value = JSON.parse(original.value); } };
  },
  template: `
  <div v-if="!perfil" class="cargando">Cargando…</div>
  <div v-else>
    <div class="encabezado-pagina">
      <p class="etiqueta">Perfiles</p>
      <h1>Formato, diccionarios e intercambio</h1>
      <p class="secundario">Todo lo que se edita aquí se guarda como versión nueva y queda en el historial.</p>
    </div>
    <div class="pestanas" role="tablist">
      <button role="tab" :class="{activa: pestana==='formato'}" @click="pestana='formato'">Perfil de formato</button>
      <button role="tab" :class="{activa: pestana==='diccionario'}" @click="pestana='diccionario'">Diccionario y excepciones</button>
      <button role="tab" :class="{activa: pestana==='intercambio'}" @click="pestana='intercambio'">Exportar e importar</button>
    </div>

    <section v-if="pestana==='formato'" class="tarjeta">
      <h2>{{ perfil.nombre }} · {{ perfil._meta.version }}</h2>
      <p class="secundario pequeno">Vacío = «sin definir»: no se verifica (solo se controla lo que fijan las normas de la revista).
        Cada propiedad definida es una regla del paquete «Formato» y se puede llevar a otra caja en el tablero.</p>
      <div style="overflow:auto"><table>
        <thead><tr><th>Elemento</th><th v-for="[k, n] in PROPS_FORMATO" :key="k" class="pequeno">{{ n }}</th></tr></thead>
        <tbody><tr v-for="[el, nombre] in ELEMENTOS_FORMATO" :key="el">
          <td><strong>{{ nombre }}</strong></td>
          <td v-for="[k, n, tipo] in PROPS_FORMATO" :key="k">
            <select v-if="tipo==='alineacion'" :value="valor(el, k) ?? ''" @change="fijar(el, k, tipo, $event.target.value)" :aria-label="nombre + ' ' + n">
              <option value="">—</option><option>izquierda</option><option>centro</option><option>derecha</option><option>justificado</option></select>
            <select v-else-if="tipo==='bool'" :value="valor(el, k) === true ? 'si' : valor(el, k) === false ? 'no' : ''"
                    @change="fijar(el, k, tipo, $event.target.value)" :aria-label="nombre + ' ' + n">
              <option value="">—</option><option value="si">sí</option><option value="no">no</option></select>
            <input v-else type="text" :value="valor(el, k) ?? ''" @change="fijar(el, k, tipo, $event.target.value)"
                   style="width:80px" :aria-label="nombre + ' ' + n">
          </td></tr></tbody></table></div>
      <div class="rejilla dos" style="margin-top:16px">
        <div class="pila"><h3>Página</h3>
          <label class="fila">Tamaño <select v-model="perfil.pagina.tamano"><option :value="null">—</option><option>A4</option></select></label>
          <label class="fila">Márgenes (cm) <input type="number" step="0.01" v-model.number="perfil.pagina.margenes_cm" style="width:90px"></label></div>
        <div class="pila"><h3>Texto</h3>
          <label class="fila">Extensión (palabras) <input type="number" v-model.number="perfil.texto.extension_palabras[0]" style="width:90px">
            a <input type="number" v-model.number="perfil.texto.extension_palabras[1]" style="width:90px"></label>
          <label class="fila">Resumen (palabras) <input type="number" v-model.number="perfil.texto.resumen_palabras[0]" style="width:80px">
            a <input type="number" v-model.number="perfil.texto.resumen_palabras[1]" style="width:80px"></label>
          <label class="fila">Palabras clave (máximo) <input type="number" v-model.number="perfil.texto.palabras_clave_max" style="width:80px"></label>
          <label class="fila"><input type="checkbox" v-model="perfil.evitar.subrayado"> Avisar subrayados</label>
          <label class="fila"><input type="checkbox" v-model="perfil.evitar.mayusculas"> Avisar mayúsculas sostenidas</label></div>
      </div>
      <h3 style="margin-top:20px">Historial del perfil</h3>
      <table><tbody><tr v-for="h in historial" :key="h.version">
        <td><strong>{{ h.version }}</strong> <span v-if="h.version===perfil._meta.version" class="insignia azul">vigente</span></td>
        <td>{{ fecha(h.fecha) }}</td><td>{{ h.nota }}</td>
        <td><button v-if="h.version!==perfil._meta.version" class="boton chico contorno" @click="restaurarPerfil(h.version)">Restaurar</button></td>
      </tr></tbody></table>
      <div v-if="hayCambios" class="barra-cambios" role="region" aria-label="Cambios sin guardar">
        <strong>Perfil con cambios</strong>
        <input type="text" v-model="nota" placeholder="Nota de la versión">
        <button class="boton" @click="guardarPerfil">Guardar como versión nueva</button>
        <button class="boton contorno" @click="descartar">Descartar</button>
      </div>
    </section>

    <section v-else-if="pestana==='diccionario'" class="tarjeta">
      <h2>Diccionario y excepciones</h2>
      <p class="secundario pequeno">Cada entrada afecta <strong>solo</strong> a las reglas que se indican (nunca a todas). Las de un solo
        artículo se agregan desde el informe («Agregar excepción»).</p>
      <div class="fila" style="margin-bottom:12px">
        <input type="text" v-model="nueva.forma" placeholder="Forma, p. ej. Quilmes" style="max-width:180px">
        <input type="text" v-model="nueva.reglas" placeholder="Reglas, p. ej. MORFOLOGIK_RULE_ES" style="max-width:280px">
        <select v-model="nueva.tipo"><option value="no_alertar">No alertar</option><option value="nombres_propios">Nombre propio</option>
          <option value="apellidos">Apellido</option><option value="toponimos">Topónimo</option><option value="siglas">Sigla</option>
          <option value="terminologia">Terminología</option><option value="extranjerismos_admitidos">Extranjerismo admitido</option>
          <option value="variantes_regionales">Variante regional</option></select>
        <input type="text" v-model="nueva.nota" placeholder="Nota (opcional)" style="max-width:200px">
        <button class="boton" @click="agregarEntrada">Agregar</button>
      </div>
      <p class="secundario pequeno">Regla de ortografía de LanguageTool: <code>MORFOLOGIK_RULE_ES</code>.</p>
      <table><thead><tr><th>Forma</th><th>Tipo</th><th>Alcance</th><th>Reglas</th><th>Nota</th><th></th></tr></thead>
        <tbody><tr v-for="x in entradas" :key="x.id">
          <td><strong>{{ x.forma }}</strong></td><td class="pequeno">{{ x.tipo }}</td>
          <td class="pequeno">{{ x.solo_lectura ? 'general (incluido)' : x.alcance === 'articulo' ? 'artículo ' + x.expediente : 'todos los artículos' }}</td>
          <td class="mono pequeno">{{ x.reglas.join(', ') }}</td><td class="pequeno">{{ x.nota }}</td>
          <td><button v-if="!x.solo_lectura" class="enlace pequeno" @click="quitarEntrada(x)">Quitar</button></td></tr></tbody></table>
    </section>

    <section v-else class="rejilla dos">
      <div class="tarjeta pila">
        <h2>Exportar</h2>
        <p class="secundario pequeno">Para compartir los criterios con otra instalación. No incluyen artículos ni excepciones por artículo.</p>
        <a class="boton contorno" href="/api/paquetes/RE-ESTILO/exportar">Hoja de estilo (RE-ESTILO.json)</a>
        <a class="boton contorno" href="/api/politica/exportar">Política vigente (qué se hace con cada regla)</a>
      </div>
      <div class="tarjeta pila">
        <h2>Importar</h2>
        <p class="secundario pequeno">Antes de incorporar se valida el archivo, se ejecutan los ejemplos de cada regla y se muestran las diferencias.
          Lo importado se guarda como versión nueva: la anterior queda en el historial.</p>
        <label class="pila"><strong>Hoja de estilo</strong><input type="file" accept=".json" @change="leerArchivo($event, 'paquete')"></label>
        <label class="pila"><strong>Política</strong><input type="file" accept=".json" @change="leerArchivo($event, 'politica')"></label>
        <div v-if="previa" class="aviso pequeno">
          <p v-if="!previa.valido" class="mal"><strong>No se puede importar:</strong> {{ previa.errores.join(' ') }}</p>
          <template v-else>
            <p><strong>Diferencias con lo vigente:</strong></p>
            <p>Agrega: {{ previa.agrega.length }} <span class="mono">{{ previa.agrega.slice(0, 8).join(', ') }}</span></p>
            <p>Cambia: {{ previa.cambia.length }} <span class="mono">{{ previa.cambia.slice(0, 8).join(', ') }}</span></p>
            <p>Quita: {{ previa.quita.length }} <span class="mono">{{ previa.quita.slice(0, 8).join(', ') }}</span></p>
            <p><button class="boton" @click="confirmarImportacion">Importar</button>
              <button class="boton contorno" @click="previa=null">Cancelar</button></p>
          </template>
        </div>
      </div>
    </section>
  </div>`,
};

// ------------------------------------------------------------------ Evaluación
const VistaEvaluacion = {
  props: ["ruta", "estado"], emits: ["aviso"],
  setup(_, { emit }) {
    const ev = ref(null), corpus = ref(null), evaluando = ref(false);
    async function cargar() { try { ev.value = await api("GET", "/api/evaluacion"); } catch (e) { emit("aviso", e.message, true); } }
    async function evaluarCorpus() {
      evaluando.value = true;
      try { corpus.value = await api("GET", "/api/evaluacion/corpus"); } catch (e) { emit("aviso", e.message, true); }
      evaluando.value = false;
    }
    const pct = (x) => x === null || x === undefined ? "—" : Math.round(x * 100) + " %";
    onMounted(cargar);
    return { ev, corpus, evaluando, evaluarCorpus, pct, RETRO };
  },
  template: `
  <div>
    <div class="encabezado-pagina">
      <p class="etiqueta">Evaluación</p>
      <h1>¿Qué tan bien funcionan las reglas?</h1>
      <p class="secundario">Solo conteos: nada de esta página contiene texto de los artículos. Se calcula en esta computadora.</p>
    </div>
    <div class="rejilla dos">
      <section class="tarjeta">
        <div class="fila separar"><h2>Valoraciones del uso</h2>
          <a class="boton chico contorno" href="/api/evaluacion/exportar">Descargar (sin texto)</a></div>
        <p class="secundario pequeno">Surgen de las valoraciones que marcás en cada informe (aceptada, falso positivo…). Sirven para
          ajustar el tablero: una regla con muchos falsos positivos conviene pasarla a «alerta» o agregarle excepciones.</p>
        <p v-if="!ev" class="cargando">Cargando…</p>
        <template v-else>
          <p>{{ ev.revisiones }} revisiones · {{ ev.palabras_revisadas }} palabras revisadas</p>
          <div style="max-height:520px;overflow:auto"><table>
            <thead><tr><th>Regla</th><th>Obs.</th><th>Valoradas</th><th>Aceptadas o útiles</th><th>Falsos positivos</th><th></th></tr></thead>
            <tbody><tr v-for="f in ev.por_regla" :key="f.regla">
              <td class="mono pequeno">{{ f.regla }}</td><td>{{ f.observaciones }}</td><td>{{ f.marcadas }}</td>
              <td>{{ pct(f.proporcion_aceptadas) }}</td><td :class="{mal: f.proporcion_falsos_positivos > 0.5}">{{ pct(f.proporcion_falsos_positivos) }}</td>
              <td><a class="pequeno" :href="'#/reglas?regla=' + encodeURIComponent(f.regla)">ajustar</a></td></tr></tbody></table></div>
        </template>
      </section>
      <div class="pila">
        <section class="tarjeta">
          <h2>Corpus de prueba</h2>
          <p class="secundario pequeno">Documentos ficticios con el resultado esperado de cada regla. Mide precisión y cobertura de las
            reglas etiquetadas (con LanguageTool, si está en marcha).</p>
          <button class="boton" :disabled="evaluando" @click="evaluarCorpus">{{ evaluando ? 'Evaluando…' : 'Evaluar con el corpus' }}</button>
          <template v-if="corpus">
            <p>{{ corpus.casos }} casos · {{ corpus.reglas_etiquetadas }} reglas · precisión {{ pct(corpus.total.precision) }} ·
              cobertura {{ pct(corpus.total.cobertura) }} · {{ corpus.segundos }} s</p>
            <table><thead><tr><th>Regla</th><th>VP</th><th>FP</th><th>FN</th></tr></thead>
              <tbody><tr v-for="(v, r) in corpus.por_regla" :key="r" :class="{mal: v.fp || v.fn}">
                <td class="mono pequeno">{{ r }}</td><td>{{ v.vp }}</td><td>{{ v.fp }}</td><td>{{ v.fn }}</td></tr></tbody></table>
          </template>
        </section>
        <section class="tarjeta">
          <h2>Con artículos reales (en tu computadora)</h2>
          <p class="secundario pequeno">Poné pares <code>NOMBRE_original.docx</code> y <code>NOMBRE_corregido.docx</code> en una carpeta
            que no esté en la nube y ejecutá, desde la carpeta del programa:</p>
          <pre class="pequeno" style="white-space:pre-wrap">componentes\\python\\python\\python.exe -m app.editorial.evaluar pares "C:\\ruta\\pares" --salida informe.json --lt http://127.0.0.1:8081</pre>
          <p class="secundario pequeno">Cruza las observaciones del asistente con las correcciones hechas a mano. El informe tiene solo
            conteos (ni texto ni nombres de archivo): es lo que se puede compartir para mejorar las reglas.</p>
        </section>
      </div>
    </div>
  </div>`,
};

// ------------------------------------------------------------------ Estado
const VistaEstado = {
  props: ["ruta", "estado"], emits: ["aviso", "refrescar-estado"],
  setup() { return { nombrePaquete }; },
  template: `
  <div>
    <div class="encabezado-pagina">
      <p class="etiqueta">Estado</p>
      <h1>Componentes</h1>
      <p class="secundario">Todo funciona dentro de esta computadora. Ningún componente se conecta a internet durante la revisión.</p>
    </div>
    <div v-if="!estado" class="cargando">Consultando…</div>
    <div v-else class="rejilla dos">
      <section class="tarjeta"><h3>LanguageTool</h3>
        <p :class="estado.languagetool.activo ? 'ok' : 'mal'">{{ estado.languagetool.activo ? 'Activo · versión ' + estado.languagetool.version : 'No disponible' }}</p>
        <p class="secundario pequeno">Dirección: <code>{{ estado.languagetool.direccion }}</code></p>
        <p v-if="!estado.languagetool.activo" class="aviso pequeno">Sin LanguageTool se pueden ingresar documentos y editar reglas, pero no revisar.</p>
      </section>
      <section class="tarjeta"><h3>Aplicación</h3>
        <p class="ok">Activa</p><p class="secundario pequeno">Dirección: <code>{{ estado.app.direccion }}</code> (solo esta computadora)</p>
      </section>
      <section class="tarjeta"><h3>Datos</h3>
        <p class="secundario pequeno">Expedientes, versiones y políticas: <code>{{ estado.datos }}</code></p>
        <p v-if="estado.carpetas_en_nube && estado.carpetas_en_nube.length" class="aviso error pequeno">
          Carpetas que parecen sincronizadas con la nube: <span v-for="c in estado.carpetas_en_nube" :key="c"><code>{{ c }}</code> </span></p>
        <p v-if="estado.datos_en_nube" class="aviso error pequeno">La carpeta de datos parece sincronizada con {{ estado.datos_en_nube }}.</p>
        <p class="secundario pequeno">Temporales (se vacían al iniciar): <code>{{ estado.temporales }}</code></p>
        <p class="secundario pequeno">Carpetas de artículos: <span v-for="c in estado.carpetas" :key="c"><code>{{ c }}</code> </span>
          <span v-if="!estado.carpetas.length">ninguna (agregala en Documentos)</span></p>
      </section>
      <section class="tarjeta"><h3>Paquetes de reglas</h3>
        <p v-for="p in estado.paquetes || []" :key="p.id" class="pequeno">{{ nombrePaquete(p.id) }} v{{ p.version }}
          <span :class="p.activo ? 'ok' : 'secundario'">{{ p.activo ? 'activo' : 'desactivado' }}</span></p>
        <p class="secundario pequeno">Perfil de formato vigente: {{ estado.perfil_formato }}</p>
      </section>
      <section class="tarjeta"><h3>Usuario</h3>
        <p>{{ estado.usuario }}</p><p class="secundario pequeno">Sin inicio de sesión por ahora; está previsto agregarlo más adelante.</p>
      </section>
    </div>
    <p style="margin-top:16px"><button class="boton contorno" @click="$emit('refrescar-estado')">Actualizar</button></p>
  </div>`,
};

// ------------------------------------------------------------------ app
createApp({
  setup() {
    const ruta = ref(leerRuta()), estado = ref(null), notificaciones = ref([]);
    let contador = 0;
    window.addEventListener("hashchange", () => { ruta.value = leerRuta(); window.scrollTo(0, 0); });
    const vistas = { documentos: VistaDocumentos, expediente: VistaExpediente, revision: VistaRevision,
                     reglas: VistaReglas, perfiles: VistaPerfiles, evaluacion: VistaEvaluacion, estado: VistaEstado };
    const vistaActual = computed(() => vistas[ruta.value.vista] || VistaDocumentos);
    async function cargarEstado() { try { estado.value = await api("GET", "/api/estado"); } catch (_) { estado.value = null; } }
    function avisar(texto, error = false) {
      const id = ++contador; notificaciones.value.push({ id, texto, error });
      setTimeout(() => notificaciones.value = notificaciones.value.filter(n => n.id !== id), error ? 7000 : 3500);
    }
    onMounted(() => { cargarEstado(); setInterval(cargarEstado, 15000); });
    return { ruta, estado, notificaciones, vistaActual, avisar, cargarEstado,
             ltActivo: computed(() => estado.value && estado.value.languagetool.activo) };
  },
}).mount("#app");
