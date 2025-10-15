import asyncio
from typing import Optional
from contextlib import AsyncExitStack

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from anthropic import Anthropic
from dotenv import load_dotenv

load_dotenv()  # carga las variables de entorno como la clave de la API

class MCPClient:
    def __init__(self):
        # Inicializa la sesión y el objeto cliente
        self.session: Optional[ClientSession] = None
        self.exit_stack = AsyncExitStack()
        self.anthropic = Anthropic()

    async def conecta_servidor(self, ruta_script_servidor: str):
        """
        Conexión a un servidor MCP
        
        Args:
            ruta_script_servidor: Ruta al script que define el servidor
        """
        print("La ruta del servidor es", ruta_script_servidor)
        es_python = ruta_script_servidor.endswith('.py')
        es_js = ruta_script_servidor.endswith('.js')
        if not (es_python or es_js):
            raise ValueError("El servidor debe codificarse en un archivo .py o .js .")
            
        comando = "python" if es_python else "node"
        parametros_servidor = StdioServerParameters(
            command=comando,
            args=[ruta_script_servidor],
            env=None
        )
        
        stdio_transport = await self.exit_stack.enter_async_context(stdio_client(parametros_servidor))
        self.stdio, self.write = stdio_transport
        self.session = await self.exit_stack.enter_async_context(ClientSession(self.stdio, self.write))
        
        await self.session.initialize()
        
        # Recuperamos las herramientas disponibles
        response = await self.session.list_tools()
        herramientas = response.tools
        print("\nLas herramientas disponibles son:", [herramienta.name for herramienta in herramientas])

    async def procesa_query(self, query: str) -> str:
        """
        Procesa una query usando Claude y las herramientas disponibles"""
        mensajes = [
            {
                "role": "user",
                "content": query
            }
        ]

        respuesta_herramientas = await self.session.list_tools()
        herramientas_disponibles = [{ 
            "name": herramienta.name,
            "description": herramienta.description,
            "input_schema": herramienta.inputSchema
        } for herramienta in respuesta_herramientas.tools]

        # Initial Claude API call
        respuesta_claude = self.anthropic.messages.create(
            model="claude-3-5-sonnet-20241022",
            max_tokens=1000,
            messages=mensajes,
            tools=herramientas_disponibles
        )

        # Process response and handle tool calls
        texto_procesado = []

        for contenido in respuesta_claude.content:
            if contenido.type == 'text':
                texto_procesado.append(contenido.text)
            elif contenido.type == 'tool_use':
                nombre_herramienta = contenido.name
                args_herramienta = contenido.input
                
                # Execute tool call
                resultado_herramienta = await self.session.call_tool(nombre_herramienta, args_herramienta)
                texto_procesado.append(f"[Invocando la herramienta {nombre_herramienta} con los argumentos {args_herramienta}]")

                # Continue conversation with tool results
                if hasattr(contenido, 'text') and contenido.text:
                    mensajes.append({
                      "role": "assistant",
                      "content": contenido.text
                    })
                mensajes.append({
                    "role": "user", 
                    "content": resultado_herramienta.content
                })

                # Get next response from Claude
                respuesta_claude = self.anthropic.messages.create(
                    model="claude-3-5-sonnet-20241022",
                    max_tokens=1000,
                    messages=mensajes,
                )

                texto_procesado.append(respuesta_claude.content[0].text)

        return "\n".join(texto_procesado)

    async def bucle_chat(self):
        """
        Ejecute un bucle interactivo para mantener la conversación
        """
        print("\n ¡El cliente MCP ha arrancado correctamente!")
        print("Envía tus consultas o 's' para detener la ejecución.")
        
        while True:
            try:
                consulta = input("\nQuery: ").strip()
                
                if consulta.lower() == 's':
                    break
                    
                respuesta = await self.procesa_query(consulta)
                print("\n" + respuesta)
                    
            except Exception as e:
                print(f"\nError: {str(e)}")
    
    async def cleanup(self):
        """
        Elimina los recursos al terminar la ejecución
        """
        await self.exit_stack.aclose()


async def main():
    if len(sys.argv) < 2:
        print("Usage: python client.py <path_to_server_script>")
        sys.exit(1)
        
    cliente = MCPClient()
    try:
        await cliente.conecta_servidor(sys.argv[1])
        await cliente.bucle_chat()
    finally:
        await cliente.cleanup()

if __name__ == "__main__":
    import sys
    asyncio.run(main())