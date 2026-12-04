// Recorrido de punta a punta en el navegador (documentos ficticios).
// Uso: node pruebas/e2e/recorrido.js http://127.0.0.1:8765 CARPETA_CAPTURAS
// Requiere la app y LanguageTool en marcha, y un .docx ficticio en la carpeta de ingreso.
const { chromium } = require("playwright");
const path = require("path");

const BASE = process.argv[2] || "http://127.0.0.1:8765";
const CAPTURAS = process.argv[3] || ".";
const CARPETA_LOCAL = process.argv[4];   // carpeta con un .docx ficticio para agregar desde la interfaz

function verificar(condicion, mensaje) {
  if (!condicion) throw new Error("FALLÓ: " + mensaje);
  console.log("✔ " + mensaje);
}

// Espera a que terminen de cargar las tipografías y a que el elemento no se mueva.
async function esperarEstable(pagina, el) {
  await pagina.evaluate(() => document.fonts.ready);
  let previa = null;
  for (let i = 0; i < 20; i++) {
    const caja = JSON.stringify(await el.boundingBox());
    if (caja === previa) return;
    previa = caja;
    await pagina.waitForTimeout(150);
  }
}

// Arrastra con movimientos reales del mouse (como una persona). No se usa
// dragTo de Playwright porque desplaza la página antes de iniciar el arrastre
// y puede tomar el elemento vecino.
async function arrastrar(pagina, origen, destino) {
  const a = await origen.boundingBox();
  const x = a.x + a.width / 2, y = a.y + 20;
  await pagina.mouse.move(x, y);
  await pagina.mouse.down();
  await pagina.mouse.move(x + 15, y + 15, { steps: 5 });   // inicia el arrastre
  const b = await destino.boundingBox();
  await pagina.mouse.move(b.x + b.width / 2, b.y + 80, { steps: 15 });
  await pagina.mouse.up();
}

let paginaGlobal = null;
(async () => {
  const navegador = await chromium.launch();
  const pagina = await navegador.newPage({ viewport: { width: 1400, height: 950 }, deviceScaleFactor: 2 });
  const errores = [];
  pagina.on("pageerror", (e) => errores.push(e.message));
  // Ninguna petición puede salir de esta computadora.
  const externas = [];
  pagina.on("request", (r) => { if (!r.url().startsWith(BASE)) externas.push(r.url()); });
  paginaGlobal = pagina;
  const captura = (n) => pagina.screenshot({ path: path.join(CAPTURAS, n), fullPage: true });

  // 1. Documentos
  await pagina.goto(BASE + "/#/documentos");
  await pagina.getByText("Artículos en revisión").waitFor();
  await pagina.getByText("LanguageTool activo").waitFor();
  await captura("01_documentos.png");
  verificar(await pagina.getByText("INVENTADA_ARTICULOS_LIBRES.docx").isVisible(), "se lista el artículo de la carpeta del repositorio");

  // 1b. Agregar una carpeta local desde la interfaz e ingresar desde ella
  if (CARPETA_LOCAL) {
    await pagina.getByRole("tab", { name: "+ Agregar carpeta" }).click();
    await pagina.getByPlaceholder("Ej.: C:").fill(CARPETA_LOCAL);
    await pagina.getByPlaceholder("Ej.: Número 3").fill("Carpeta de prueba");
    await pagina.getByRole("button", { name: "Agregar carpeta" }).click();
    await pagina.getByRole("tab", { name: "Carpeta de prueba" }).waitFor();
    await pagina.getByText("LOCAL_DOSSIER.docx").waitFor();
    await captura("01b_carpeta_local.png");
    await pagina.getByRole("button", { name: "Ingresar" }).first().click();
    await pagina.locator("strong", { hasText: "v001 · Original" }).waitFor();
    verificar(true, "se agregó una carpeta local y se ingresó un documento desde ella");
    await pagina.goto(BASE + "/#/documentos");
    await pagina.getByRole("tab", { name: "Repositorio" }).click();
    await pagina.getByText("INVENTADA_ARTICULOS_LIBRES.docx").waitFor();
  }

  // 2. Ingreso → expediente con versión original
  await pagina.getByRole("button", { name: "Ingresar" }).first().click();
  await pagina.locator("strong", { hasText: "v001 · Original" }).waitFor();
  await captura("02_expediente.png");
  verificar(true, "el ingreso crea el expediente con la versión v001 original");

  // 3. Revisión → informe
  await pagina.getByRole("button", { name: "Revisar", exact: true }).first().click();
  await pagina.getByText("Informe de revisión").waitFor({ timeout: 60000 });
  await pagina.locator(".cifra").first().waitFor();
  const total = Number(await pagina.locator(".cifra .n").first().innerText());
  verificar(total > 0, `el informe muestra ${total} observaciones`);
  verificar(await pagina.getByText("posible cita").first().isVisible(), "las posibles citas están marcadas");
  await captura("03_informe.png");
  const pestanasPaquete = await pagina.locator(".pestanas button").allInnerTexts();
  verificar(pestanasPaquete.some(x => x.startsWith("LanguageTool")) && pestanasPaquete.length >= 3,
            "el informe separa las observaciones por paquete: " + pestanasPaquete.join(" · "));
  await pagina.locator("select[aria-label='Valoración']").first().selectOption("aceptada");
  await pagina.waitForTimeout(300);
  verificar(true, "se puede valorar una observación (retroalimentación)");
  const antes = await pagina.locator("td .mono", { hasText: /^AGREEMENT_SUBJECT_VERB$/ }).count();
  verificar(antes === 0, "sin activar, la regla de concordancia AGREEMENT_SUBJECT_VERB no aparece");

  // 4. Reglas: arrastrar con el mouse una regla a una caja
  await pagina.goto(BASE + "/#/reglas");
  await pagina.getByText("Qué hacer con cada regla").waitFor();
  await pagina.getByPlaceholder("Buscar por nombre o descripción").fill("AGREEMENT_SUBJECT_VERB");
  const chip = pagina.locator("#regla-AGREEMENT_SUBJECT_VERB");
  await chip.waitFor();
  await esperarEstable(pagina, chip);
  const caja = pagina.locator(".caja.comentario");
  await arrastrar(pagina, chip, caja);
  await caja.locator(".id", { hasText: /^AGREEMENT_SUBJECT_VERB$/ }).waitFor();
  const enCaja = await caja.locator(".id").allInnerTexts();
  verificar(enCaja.includes("AGREEMENT_SUBJECT_VERB") && !enCaja.includes("AGREEMENT_SUBJECT_VERB_INTERROGATIVE"),
            "la regla exacta (apagada por defecto) se arrastró a «Dejar como comentario»");
  await pagina.getByText("Hay cambios sin guardar").waitFor();
  await pagina.getByPlaceholder("Nota de la versión").fill("Activar concordancia sujeto/verbo");
  await captura("04_reglas_arrastre.png");
  await pagina.getByRole("button", { name: "Guardar como versión nueva" }).click();
  await pagina.getByText("Política guardada como p002").waitFor();
  verificar(true, "la política se guardó como versión p002");
  await pagina.getByRole("tab", { name: "Historial", exact: true }).click();
  await pagina.getByText("Activar concordancia sujeto/verbo").waitFor();
  await captura("05_historial.png");

  // 5. Nueva revisión con la política p002: aparece la regla activada
  await pagina.goto(BASE + "/#/documentos");
  await pagina.locator("a.tarjeta", { hasText: "INVENTADA_ARTICULOS_LIBRES" }).click();
  await pagina.locator("strong", { hasText: "v001 · Original" }).waitFor();
  await pagina.getByRole("button", { name: "Revisar", exact: true }).last().click();
  await pagina.getByText("Informe de revisión").waitFor({ timeout: 60000 });
  await pagina.getByText("política p002").waitFor();
  await pagina.locator("td .mono", { hasText: /^AGREEMENT_SUBJECT_VERB$/ }).first().waitFor();
  verificar(true, "con la política p002 la regla activada detecta el error de concordancia");
  await captura("06_informe_p002.png");

  // 5b. Elementos y formato: aplicar en una copia nueva; comparar versiones
  await pagina.getByRole("link", { name: /INVENTADA_ARTICULOS_LIBRES/ }).first().click();
  await pagina.locator("strong", { hasText: "v001 · Original" }).waitFor();
  await pagina.getByRole("button", { name: "Elementos y formato" }).last().click();
  await pagina.getByText("Formato frente al perfil").first().waitFor();
  await pagina.getByText("Clasificación de los párrafos").waitFor();
  await captura("06b_elementos_formato.png");
  const marcadas = await pagina.locator("#panel-modelo input[type=checkbox]:checked").count();
  if (marcadas) {
    await pagina.getByRole("button", { name: "Aplicar lo marcado en una versión nueva" }).click();
    await pagina.locator("strong", { hasText: "Formato aplicado" }).first().waitFor();
    verificar(true, `se aplicó el formato (${marcadas} propiedades) en una versión nueva`);
  } else {
    verificar(true, "el formato ya cumple el perfil: nada que aplicar");
  }
  await pagina.getByRole("button", { name: "Comparar", exact: true }).click();
  await pagina.getByText(/^Comparación v\d{3}/).waitFor();
  await captura("06c_comparacion.png");
  verificar(true, "se compararon dos versiones");

  // 5c. Hoja de estilo: nueva regla sin programar, probada antes de guardar
  await pagina.goto(BASE + "/#/reglas?pestana=nueva");
  await pagina.getByText("Nueva regla de la hoja de estilo").waitFor();
  await pagina.getByPlaceholder("Una forma por línea").fill("socio-ecológico");
  await pagina.getByPlaceholder("p. ej., socioecológico").fill("socioecológico");
  await pagina.getByPlaceholder("Un enfoque socio-ecológico.").fill("Un enfoque socio-ecológico.");
  await pagina.getByPlaceholder("Un enfoque socioecológico.").fill("Un enfoque socioecológico.");
  await pagina.getByRole("button", { name: "Probar" }).click();
  await pagina.getByText("Todos los ejemplos dan el resultado esperado.").waitFor();
  await captura("06d_nueva_regla.png");
  await pagina.getByRole("button", { name: "Guardar regla" }).click();
  await pagina.getByText(/Regla RE-ESTILO\..* guardada/).waitFor();
  verificar(true, "se creó, probó y guardó una regla propia desde el formulario");
  await pagina.getByRole("tab", { name: "Paquetes" }).click();
  await pagina.getByText("APA 7 (adaptación al español)").waitFor();
  await captura("06e_paquetes.png");

  // 5d. Perfiles y evaluación
  await pagina.goto(BASE + "/#/perfiles");
  await pagina.getByText("Normas de formato de Revista de Ejemplo").waitFor();
  await captura("06f_perfil_formato.png");
  await pagina.goto(BASE + "/#/evaluacion");
  await pagina.getByRole("button", { name: "Evaluar con el corpus" }).click();
  await pagina.getByText(/casos · \d+ reglas · precisión/).waitFor({ timeout: 120000 });
  await captura("06g_evaluacion.png");
  verificar(true, "la evaluación con el corpus sintético funciona");

  // 6. Estado
  await pagina.goto(BASE + "/#/estado");
  await pagina.getByText("Componentes").waitFor();
  await captura("07_estado.png");

  verificar(errores.length === 0, "sin errores de JavaScript" + (errores.length ? ": " + errores.join(" | ") : ""));
  verificar(externas.length === 0, "ninguna petición fuera de 127.0.0.1" + (externas.length ? ": " + externas.join(", ") : ""));
  await navegador.close();
})().catch(async (e) => {
  console.error(e.message);
  if (paginaGlobal) await paginaGlobal.screenshot({ path: path.join(CAPTURAS, "error.png"), fullPage: false }).catch(() => {});
  process.exit(1);
});
