from flask import Flask, request, jsonify
from flask_cors import CORS
import time
from urllib.parse import urlencode
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager
import os

app = Flask(__name__)

# HABILITAR CORS: Permite que tu frontend (en otro hosting) se conecte aquí.
# Para mayor seguridad en producción, cambia "*" por tu dominio real (ej: "https://mi-web.netlify.app")
CORS(app, resources={r"/api/*": {"origins": "*"}})

AEROLINEAS = {
    "AV": "Avianca", "LA": "Latam", "P5": "Wingo", "JA": "JetSmart",
    "VE": "Clic Air", "AA": "American Airlines", "CM": "Copa Airlines", 
    "DL": "Delta", "IB": "Iberia", "9R": "Satena", "NK": "Spirit"
}

def configurar_browser():
    opts = Options()
    # Opciones necesarias para correr en Docker (Render)
    opts.add_argument("--headless") 
    opts.add_argument("--no-sandbox") 
    opts.add_argument("--disable-dev-shm-usage")
    opts.add_argument("--disable-gpu")
    opts.add_argument("--window-size=1920,1080") 
    opts.add_argument("--disable-blink-features=AutomationControlled")
    opts.add_argument("--log-level=3")
    opts.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/115.0.0.0 Safari/537.36")
    
    return webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=opts)

def obtener_url(origen, destino, fecha):
    # LÓGICA: Para buscar un trayecto específico, usamos tripMode=1 (Solo ida)
    base = "https://www.tiquetesbaratos.com/es/vuelos/resultados"
    params = {
        'startingFromAirport': origen, 
        'returningFromAirport': destino,
        'startingFromDateTime': fecha, 
        'returningFromDateTime': '', 
        'tripMode': '1', 
        'adults': '1'
    }
    return f"{base}?{urlencode(params)}"

def scrapear_trayecto(origen, destino, fecha, driver):
    url = obtener_url(origen, destino, fecha)
    print(f"   >> Buscando trayecto: {origen} -> {destino} ({fecha})")
    driver.get(url)
    
    vuelos_encontrados = []
    try:
        wait = WebDriverWait(driver, 20)
        wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "div[class*='c-bar-info']")))
        time.sleep(2) 
        
        filas = driver.find_elements(By.CSS_SELECTOR, "div[class*='c-bar-info']")
        
        for fila in filas:
            try:
                cod = fila.get_attribute("data-airline")
                nombre = AEROLINEAS.get(cod, cod)
                horarios = fila.find_elements(By.CSS_SELECTOR, ".color-time")
                salida = horarios[0].text if len(horarios)>0 else "N/A"
                llegada = horarios[1].text if len(horarios)>1 else "N/A"
                duracion = fila.find_element(By.CSS_SELECTOR, ".c-line-f .font-12").text
                
                try:
                    stops_btn = fila.find_element(By.CSS_SELECTOR, "p[id='viewDetail'] button")
                    paradas = stops_btn.get_attribute("textContent").strip()
                except: 
                    paradas = "Info no disponible"

                try: precio = fila.find_element(By.CSS_SELECTOR, ".currency-display").text.strip()
                except: precio = "Agotado"

                if precio and precio != "Agotado":
                    vuelos_encontrados.append({
                        "aerolinea": nombre, "salida": salida, "llegada": llegada,
                        "duracion": duracion, "paradas": paradas, "precio": precio
                    })
            except: continue
    except Exception as e:
        print(f"   ⚠️  No se encontraron vuelos o hubo error: {e}")
    
    return vuelos_encontrados

@app.route('/api/buscar', methods=['POST'])
def buscar_vuelos():
    data = request.json
    origen = data.get('origen', 'BOG')
    destino = data.get('destino', 'MDE')
    f_inicio = data.get('fechaInicio')
    f_fin = data.get('fechaFin')
    
    try: modo = int(data.get('tripMode', 1))
    except: modo = 1
    
    print(f"\n✈️  Iniciando proceso de scraping...")
    driver = configurar_browser()
    
    # 1. Búsqueda IDA
    vuelos_ida = scrapear_trayecto(origen, destino, f_inicio, driver)
    
    vuelos_regreso = []
    # 2. Búsqueda REGRESO (Solo si se pidió)
    if modo == 2:
        print("   >> Preparando búsqueda de regreso...")
        vuelos_regreso = scrapear_trayecto(destino, origen, f_fin, driver)

    driver.quit()

    if not vuelos_ida:
        print("❌ Error: No se encontraron vuelos de ida.")
        return jsonify({"status": "error", "message": "No se encontraron vuelos"})

    datos_finales = {
        "origen": origen, "destino": destino,
        "fecha_ida": f_inicio, "fecha_regreso": f_fin,
        "modo": modo,
        "pasajeros": f"{data.get('adultos')} Ad, {data.get('ninos')} Ni",
        "ida": vuelos_ida,
        "regreso": vuelos_regreso
    }
    
    print("✨ Búsqueda finalizada. Enviando JSON...")
    # RETORNA JSON DIRECTAMENTE AL FRONTEND
    return jsonify({"status": "success", "data": datos_finales})

if __name__ == '__main__':
    # Usamos os.environ.get para que Render asigne el puerto dinámicamente
    port = int(os.environ.get("PORT", 5000))
    app.run(host='0.0.0.0', port=port)