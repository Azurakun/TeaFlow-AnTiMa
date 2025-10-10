from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
import os

# Initialize Flask App
app = Flask(__name__, static_folder='.', static_url_path='')
CORS(app) # Enable CORS for all routes

@app.route('/')
def serve_index():
    """Serves the main HTML file."""
    return send_from_directory('.', 'index.html')

@app.route('/api/start_session', methods=['POST'])
def start_session():
    """
    API endpoint to receive user's language and topic selections.
    This is where the Gemini and ElevenLabs logic would be initiated.
    """
    try:
        data = request.json
        interface_lang = data.get('interfaceLang')
        learning_lang = data.get('learningLang')
        topic = data.get('topic')

        if not all([interface_lang, learning_lang, topic]):
            return jsonify({"status": "error", "message": "Missing required selections."}), 400

        print("Received session request:")
        print(f"  - Interface Language: {interface_lang}")
        print(f"  - Learning Language: {learning_lang}")
        print(f"  - Topic: {topic}")

        # --- AI INTEGRATION POINT ---
        # 1. Initialize Gemini 2.5 Pro with a system prompt based on the user's selections.
        #    Example prompt: "You are a friendly Japanese tutor. The user wants to practice a conversation about 'Ordering Coffee'. 
        #    Keep your responses simple and encouraging. Ask questions to keep the conversation going."

        # 2. The first message from the AI could be generated here.
        #    Example: "こんにちは！コーヒーを注文する練習をしましょう。何を飲みたいですか？" (Hello! Let's practice ordering coffee. What would you like to drink?)

        # 3. This initial AI message would be sent to ElevenLabs to generate the initial audio.
        
        # For now, we just send a success message back to the frontend.
        response_message = f"Session created for learning {learning_lang} on the topic of '{topic}'."
        
        return jsonify({
            "status": "success", 
            "message": response_message,
            "initial_ai_message": "Placeholder for the AI's first message.",
            "initial_audio_url": "Placeholder for the URL to the first audio clip from ElevenLabs."
        })

    except Exception as e:
        print(f"An error occurred: {e}")
        return jsonify({"status": "error", "message": "An internal server error occurred."}), 500

if __name__ == '__main__':
    # To run this application:
    # 1. Make sure you have Flask and Flask-CORS installed (`pip install Flask flask-cors`).
    # 2. Run this script from your terminal (`python main.py`).
    # 3. Open your web browser and go to http://127.0.0.1:5000.
    app.run(debug=True, port=5000)

