// Capturas para el README (vista por vista, sin avisos superpuestos).
// Uso: después de pruebas/e2e/recorrido.js, con la app en marcha y los datos
// ficticios que dejó ese recorrido:
//   NODE_PATH=<node_modules con playwright> node pruebas/e2e/capturas_readme.js docs/capturas
// Las capturas 05 a 08 salen del recorrido (06b, 06c, 06d y 06f).
const { chromium } = require("playwright");
const path = require("path");
const BASE = "http://127.0.0.1:8765", OUT = process.argv[2];
(async () => {
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 1400, height: 900 }, deviceScaleFactor: 2 });
  const externas = [];
  p.on("request", r => { if (!r.url().startsWith(BASE)) externas.push(r.url()); });
  async function foto(ruta, nombre, accion) {
    await p.goto(BASE + "/" + ruta); await p.waitForLoadState("networkidle");
    if (accion) await accion();
    await p.evaluate(() => document.fonts.ready); await p.waitForTimeout(800);
    await p.screenshot({ path: path.join(OUT, nombre) }); console.log("✔ " + nombre);
  }
  await foto("#/documentos", "01_documentos.png");
  await foto("#/revision/inventada-articulos-libres/1", "02_informe.png", () => p.getByText("Observaciones").first().waitFor());
  await foto("#/reglas", "03_reglas_tablero.png", () => p.getByText("Qué hacer con cada regla").waitFor());
  await foto("#/expediente/inventada-articulos-libres", "08_expediente.png", () => p.getByText("v001").first().waitFor());
  if (externas.length) throw new Error("peticiones externas: " + externas);
  console.log("✔ ninguna petición fuera de 127.0.0.1");
  await b.close();
})().catch(e => { console.error(e); process.exit(1); });
