# scripts/v11_2_capturas_dashboard.py  (v11.2)
# Toma capturas de pantalla del dashboard (Shiny) con Playwright y las guarda en outputs/figuras/.
# Uso: python3 scripts/v11_2_capturas_dashboard.py http://127.0.0.1:8765 outputs/figuras
# Requiere: pip install playwright (y un Chrome/Chromium instalado). Lo llama scripts/v11_2_dashboard_informe.R.
import sys, time
from playwright.sync_api import sync_playwright

url, salida = sys.argv[1], sys.argv[2]
PESTANAS = [("Resumen", "resumen"), ("Mahalanobis", "mahalanobis"), ("Contextuales y colectivas", "contextuales"),
            ("Consenso", "consenso"), ("Validación", "validacion"), ("Bitácora", "bitacora")]

with sync_playwright() as p:
    nav = p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
    pag = nav.new_page(viewport={"width": 1400, "height": 900})
    pag.goto(url); pag.wait_for_timeout(6000)
    for texto, nombre in PESTANAS:
        pag.locator(f"a.nav-link:has-text('{texto}')").first.click()
        pag.wait_for_timeout(5000)
        ruta = f"{salida}/v11_2_dashboard_{nombre}.png"
        pag.screenshot(path=ruta)
        print("Captura:", ruta)
    nav.close()
