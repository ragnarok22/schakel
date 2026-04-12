import uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect

app = FastAPI(
    title="Schakel Voice",
    description="Middleware orquestador para domótica y asistencia de voz 100% local.",
    version="0.1.0",
)


@app.on_event("startup")
async def startup_event():
    # Aquí cargaremos el config.yaml y validaremos que todo esté correcto
    print("🎙️ Schakel Voice iniciando...")
    print("🔗 Conectando con Home Assistant...")


@app.get("/")
async def root():
    return {"status": "online", "service": "Schakel Voice"}


@app.websocket("/ws/audio")
async def audio_endpoint(websocket: WebSocket):
    """
    Este es el túnel principal. El M5Stack enviará el audio por aquí
    y por aquí mismo le devolveremos la respuesta hablada.
    """
    await websocket.accept()
    print("📡 Satélite de voz conectado.")

    try:
        while True:
            # 1. Recibir un fragmento de audio en bytes
            audio_chunk = await websocket.receive_bytes()

            # TODO: Pasar a openWakeWord
            # TODO: Si hay palabra de activación -> Whisper -> Router LLM -> Piper -> Devolver Audio

            # Simulamos devolver un byte vacío para mantener el loop vivo en este ejemplo
            await websocket.send_bytes(b"")

    except WebSocketDisconnect:
        print("Satélite desconectado.")
    except Exception as e:
        print(f"Error en el flujo de audio: {e}")


if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
