import gradio as gr
from app.webrtc.webrtc_server import stream

# Create a UI wrapper around the FastRTC stream
with gr.Blocks() as demo:
    gr.Markdown("# 🏦 Voice Banking Assistant (Real-time)")
    
    with gr.Row():
        with gr.Column(scale=1):
            chatbot = gr.Chatbot(height=450)
            
        with gr.Column(scale=1):
            # The FastRTC Stream component provides a single-button voice interface
            # It handles Microphone selection and voice activity detection automatically
            stream.ui.render() 
            
            gr.Markdown("""### 💡 Instructions:
            1. Click the 'Microphone' icon to start.
            2. Speak your question.
            3. The assistant will detect silence and answer automatically.
            
            **Try asking:**
            - 'What is my account balance?'
            - 'What are my recent transactions?'
            """)

if __name__ == "__main__":
    demo.launch(server_port=7860)