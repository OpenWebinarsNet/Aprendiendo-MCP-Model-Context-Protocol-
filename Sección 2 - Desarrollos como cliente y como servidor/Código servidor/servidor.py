from typing import Any
import httpx
from mcp.server.fastmcp import FastMCP

# Creamos nuestro servidor
mcp = FastMCP("Alertas meteorológicas")

# Fijamos las constantes que usaremos
API_URL = "https://api.weather.gov"
AGENTE = "weather-app/1.0"

# FUNCIONES AUXILIARES

async def envia_peticion(url:str) -> dict[str, Any] | None:
    """Envía peticiones a la API de meteorología y gestiona errores"""
    headers = {
        "User-Agent" : AGENTE,
        "Accept" : "application/geo+json"
    }

    async with httpx.AsyncClient() as cliente: #abre la petición HTTP y controla el timeout y posibles errores
        try:
            respuesta = await cliente.get(url, headers=headers, timeout=40.0)
            respuesta.raise_for_status()
            return respuesta.json()
        except Exception:
            return None

def formateo_alerta(alerta:dict) -> str:
    """Convierte la respuesta de alertas en un string comprensible"""
    propiedades = alerta["properties"]
    alerta_formateada = f"""Evento: {propiedades.get('event', 'Se desconoce el evento.')} 
    Zona: {propiedades.get('areaDesc', 'Se desconoce la zona.')}
    Gravedad: {propiedades.get('severity', 'Se desconoce la gravedad.')}
    Descripción: {propiedades.get('description', 'No se dispone de descripción.')}
    Instrucciónes: {propiedades.get('instruction', 'No se dispone de instrucciones específicas.')}""" 
    return alerta_formateada

# IMPLEMENTAMOS LA HERRAMIENTA

@mcp.tool()
async def recupera_alertas(codigo_estado: str)-> str:
    """
    Obtiene alertas climatológicas en USA
    Args:
        codigo_estado: Código del estado compuesto por dos letras (CA, NY)
    """
    url = f"{API_URL}/alerts/active/area/{codigo_estado}"
    data = await envia_peticion(url)

    if not data or "features" not in data:
        return "No se ha podido encontrar ninguna alerta."

    if not data["features"]:
        return "No hay alertas activas en este estado."

    alertas = [formateo_alerta(alerta) for alerta in data["features"]]
    return "\n---\n".join(alertas)


@mcp.tool()
async def obtener_prediccion(latitud: float, longitud: float) -> str:
    """Obtener la predicción meteorológica para una ubicación.

    Args:
        latitud: Latitud de la ubicación
        longitud: Longitud de la ubicación
    """
    # Enviamos la petición a los puntos
    url_ubicacion = f"{API_URL}/points/{latitud},{longitud}"
    prediccion_ubicacion = await envia_peticion(url_ubicacion)

    if not prediccion_ubicacion:
        return "No se ha podido localizar la predicción para esa ubicación."

    # Enviamos la petición de predicción detallada
    prediccion_url = prediccion_ubicacion["properties"]["forecast"]
    informacion_prediccion = await envia_peticion(prediccion_url)

    if not informacion_prediccion:
        return "No se ha podido obtener la predicción detallada."

    # Formateamos la informacion
    periodos = informacion_prediccion["properties"]["periods"]
    predicciones = []
    for periodo in periodos[:3]:  # Mostramos solo los 3 periodos siguientes
        prediccion = f"""{periodo['name']}: Temperatura: {periodo['temperature']}°
        {periodo['temperatureUnit']}Viento: {periodo['windSpeed']} {periodo['windDirection']}
        Predicción detallada: {periodo['detailedForecast']}
"""
        predicciones.append(prediccion)

    return "\n---\n".join(predicciones)

if __name__ == "__main__":
    # Arranca el servidor
    mcp.run(transport='stdio')