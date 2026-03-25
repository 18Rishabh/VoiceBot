import uvicorn
from app.main import app
from app.webrtc.webrtc_server import stream

def main():
    print("Hello from voice-kiosk-agent!")
    print("Launching FastRTC WebRTC UI...")
    # This will mount the Gradio/FastRTC UI for the user to try 
    stream.ui.launch(server_name="0.0.0.0", server_port=7860, prevent_thread_lock=True)
    
    # Run FastAPI for REST and other endpoints
    uvicorn.run(app, host="0.0.0.0", port=8000)

if __name__ == "__main__":
    main()

