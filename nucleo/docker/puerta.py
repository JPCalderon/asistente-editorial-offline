"""Reenviador TCP mínimo: deja ENTRAR conexiones hacia el núcleo.

Uso: python puerta.py ESCUCHA_IP:PUERTO DESTINO_HOST:PUERTO
No inicia conexiones por su cuenta: solo reenvía las que recibe hacia el
destino indicado. Sin dependencias externas.
"""

import asyncio
import sys


async def tubo(lector, escritor):
    try:
        while datos := await lector.read(65536):
            escritor.write(datos)
            await escritor.drain()
    finally:
        escritor.close()


async def main(escucha: str, destino: str):
    dh, dp = destino.rsplit(":", 1)

    async def atender(lector, escritor):
        try:
            l2, e2 = await asyncio.open_connection(dh, int(dp))
        except OSError:
            escritor.close()
            return
        await asyncio.gather(tubo(lector, e2), tubo(l2, escritor), return_exceptions=True)

    eh, ep = escucha.rsplit(":", 1)
    servidor = await asyncio.start_server(atender, eh, int(ep))
    print(f"Puerta: {escucha} -> {destino}", flush=True)
    async with servidor:
        await servidor.serve_forever()


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1], sys.argv[2]))
