from flask import Flask, request, jsonify, render_template,session,redirect
from flask_cors import CORS
from story_generator import generate_story
import google.generativeai as genai
import os
import PyPDF2
import docx  # Import for DOCX file support
import json
from flask_socketio import SocketIO, join_room, leave_room, emit
from gemini_api import generate_questions
import random, string
import logging

logger = logging.getLogger(__name__)
app = Flask(__name__)
CORS(app)



@app.route('/')
def Home():
    return render_template('index.html')

GEMINI_API_KEY = "AIzaSyAfqUcEy4Ybe7SOWpP-d_a27dmzko8Fi7A"  # Replace with your actual key
genai.configure(api_key=GEMINI_API_KEY)

def generate_flashcards(text):
    """Generates flashcards from the given text using Gemini."""
    try:
        model = genai.GenerativeModel('gemini-2.0-flash')

        prompt = f"""
        Generate a maximum of 15 flashcards from the following text. Each flashcard should be a JSON object with a 'question' and 'answer'. Return only a JSON array. No markdown or extra explanation.

        Text:
        {text}

        Flashcards:
        """

        response = model.generate_content(prompt)
        flashcards_text = response.text.strip()

        # Remove triple backticks and 'json' label if present
        if flashcards_text.startswith("```"):
            flashcards_text = flashcards_text.strip("```").replace("json", "").strip()

        # Parse only up to 15 flashcards
        try:
            flashcards_json = json.loads(flashcards_text)
            return flashcards_json[:15]  # Only return first 15
        except json.JSONDecodeError as e:
            return f"Error: Gemini returned invalid JSON:\n\n{flashcards_text}"

    except Exception as e:
        return f"Error generating flashcards: {e}"


@app.route("/Flash")
def Flash():
    return render_template("flash.html")  # Load the HTML UI

# Function to extract text from PDF
def extract_text_from_pdf(pdf_file):
    text = ""
    with open(pdf_file, "rb") as file:
        reader = PyPDF2.PdfReader(file)
        for page in reader.pages:
            text += page.extract_text() + "\n"
    return text.strip()

# Function to extract text from DOCX
def extract_text_from_docx(docx_file):
    doc = docx.Document(docx_file)
    text = "\n".join([para.text for para in doc.paragraphs])
    return text.strip()

@app.route("/upload", methods=["POST"])
def upload_file():
    if "file" not in request.files:
        return jsonify({"error": "No file uploaded"}), 400

    file = request.files["file"]
    if file.filename == "":
        return jsonify({"error": "No selected file"}), 400

    # Save the uploaded file
    os.makedirs("uploads", exist_ok=True)
    file_path = os.path.join("uploads", file.filename)
    file.save(file_path)

    # Extract text based on file type
    if file.filename.endswith(".pdf"):
        extracted_text = extract_text_from_pdf(file_path)
    elif file.filename.endswith(".txt"):
        with open(file_path, "r", encoding="utf-8") as f:
            extracted_text = f.read().strip()
    elif file.filename.endswith(".docx"):
        extracted_text = extract_text_from_docx(file_path)
    else:
        return jsonify({"error": "Unsupported file format"}), 400

    flashcards = generate_flashcards(extracted_text)
  

    return render_template("flash.html", extracted_text=extracted_text, flashcards=flashcards)


@app.route('/Story-generator', methods=['GET', 'POST'])
def Story():
    if request.method == 'POST':
        title = request.form['title']
        story, definition, morals = generate_story(title)
        return render_template('story.html', title=title, story=story, definition=definition, morals=morals)
    return render_template('story.html')


app.secret_key = "quizgame_secret"
socketio = SocketIO(app, async_mode='threading')

rooms = {}

# -------------------- HELPERS -------------------- #
def generate_code():
    return ''.join(random.choices(string.ascii_uppercase + string.digits, k=5))

def calculate_result(scores):
    return {user: score * 2 for user, score in scores.items()}

# -------------------- ROUTES --------------------- #
@app.route("/Quiz-Gen")
def Quiz():
    return render_template("quiz-main.html")

@app.route("/create_room", methods=["POST"])
def create_room():
    username = request.form["username"]
    code = generate_code()
    session["room"] = code
    session["username"] = username
    rooms[code] = {
        "players": [username],
        "scores": {username: 0},
        "questions": [],
        "chat": [],
        "answers": {},
    }
    return redirect("/lobby")

@app.route("/join_room", methods=["POST"])
def join_room_route():
    code = request.form["roomcode"]
    username = request.form["username"]
    if code in rooms:
        rooms[code]["players"].append(username)
        rooms[code]["scores"][username] = 0
        session["room"] = code
        session["username"] = username
        return redirect("/lobby")
    return "Room not found"

@app.route("/lobby")
def lobby():
    return render_template("lobby.html", room=session["room"], username=session["username"])

@app.route("/start_quiz", methods=["POST"])
def start_quiz():
    code = session["room"]
    topic = request.form["topic"]

    questions = generate_questions(topic, count=15)

    if not questions:
        return "Error generating questions from Gemini.", 500

    rooms[code]["questions"] = questions
    rooms[code]["current_q"] = 0
    rooms[code]["submitted"] = {}

    return redirect("/quiz")




@app.route("/quiz")
def quiz():
    code = session["room"]
    return render_template("quiz.html", questions=rooms[code]["questions"], username=session["username"], room=code)

@app.route("/submit_score", methods=["POST"])
def submit_score():
    code = session["room"]
    username = session["username"]
    score = request.json["score"]

    rooms[code]["scores"][username] = score
    return jsonify({"status": "ok"})

@app.route("/result")
def result():
    code = session["room"]
    username = session["username"]
    score = rooms[code]["scores"][username]
    return render_template("result.html", score=score)


@app.route("/admin")
def admin():
    return render_template("admin.html", rooms=rooms)

# ---------------- SOCKET.IO EVENTS ---------------- #
@socketio.on("join_room")
def handle_join(data):
    room = data["room"]
    username = data["user"]
    join_room(room)
    emit("receive_message", {"user": "SYSTEM", "message": f"{username} joined the room."}, room=room)

@socketio.on("send_message")
def handle_message(data):
    room = session["room"]
    user = session["username"]
    message = data["message"]
    emit("receive_message", {"user": user, "message": message}, room=room)

@socketio.on("send_emoji")
def handle_emoji(data):
    room = session["room"]
    user = session["username"]
    emoji = data["emoji"]
    emit("receive_message", {"user": user, "message": emoji}, room=room)


app.config['SECRET_KEY'] = os.urandom(24)  # Use a strong, randomly generated secret key
socketio = SocketIO(app, cors_allowed_origins="*")

# Store active rooms
active_rooms = {}

# Routes
@app.route('/videocall')
def videocall():
    return render_template('Video_call.html')  # Ensure you have an `Video_call.html` in your templates folder

# Socket.IO events
@socketio.on('connect')
def handle_connect():
    logger.info(f"Client connected: {request.sid}")

@socketio.on('disconnect')
def handle_disconnect():
    logger.info(f"Client disconnected: {request.sid}")
    
    # Find and leave all rooms
    for room_id, room_info in list(active_rooms.items()):
        if request.sid in room_info['participants']:
            leave_room(room_id)
            username = room_info['participants'][request.sid]
            del room_info['participants'][request.sid]
            
            # Notify others in the room
            emit('user-left', {
                'socketId': request.sid,
                'username': username
            }, room=room_id)
            
            logger.info(f"User {username} ({request.sid}) left room {room_id}")
            
            # Remove room if empty
            if not room_info['participants']:
                del active_rooms[room_id]
                logger.info(f"Room {room_id} removed (empty)")

@socketio.on('join')
def handle_join(data):
    room_id = data['room']
    username = data['username']
    
    # Create room if it doesn't exist
    if room_id not in active_rooms:
        active_rooms[room_id] = {
            'participants': {}
        }
        logger.info(f"Room {room_id} created")
    
    # Join room
    join_room(room_id)
    active_rooms[room_id]['participants'][request.sid] = username
    
    logger.info(f"User {username} ({request.sid}) joined room {room_id}")
    
    # Notify others in the room
    for sid in active_rooms[room_id]['participants']:
        if sid != request.sid:
            emit('user-joined', {
                'socketId': request.sid,
                'username': username
            }, room=sid)

@socketio.on('ready')
def handle_ready(data):
    room_id = data['room']
    target_sid = data['to']
    
    if room_id in active_rooms and request.sid in active_rooms[room_id]['participants']:
        username = active_rooms[room_id]['participants'][request.sid]
        emit('ready', {
            'from': request.sid,
            'username': username
        }, room=target_sid)

@socketio.on('offer')
def handle_offer(data):
    room_id = data['room']
    target_sid = data['to']
    
    emit('offer', {
        'sdp': data['sdp'],
        'from': request.sid
    }, room=target_sid)

@socketio.on('answer')
def handle_answer(data):
    room_id = data['room']
    target_sid = data['to']
    
    emit('answer', {
        'sdp': data['sdp'],
        'from': request.sid
    }, room=target_sid)

@socketio.on('candidate')
def handle_candidate(data):
    room_id = data['room']
    target_sid = data['to']
    
    emit('candidate', {
        'candidate': data['candidate'],
        'from': request.sid
    }, room=target_sid)

# Set your Gemini API Key
api_key = "AIzaSyAo1Be2kIfkGFFpdedFniR52uMPQ4pmkfQ"  # Make sure you manage API keys securely
genai.configure(api_key=api_key)


@app.route('/mockinter')
def index():
    return render_template('mock.html')

@app.route('/generate-questions', methods=['POST'])
def generate_question():
    data = request.json
    role = data.get('role', '')
    difficulty = data.get('difficulty', 'beginner')

    # Handle missing role
    if not role:
        return jsonify({"error": "Role is required."})

    # Adjust prompt for different difficulty levels
    if difficulty == 'beginner':
        prompt = f"Generate 10 beginner-level mock interview questions for a candidate applying for the role of '{role}'. Provide only the questions."
    elif difficulty == 'intermediate':
        prompt = f"Generate 10 intermediate-level mock interview questions for a candidate applying for the role of '{role}'. Provide only the questions."
    elif difficulty == 'advanced':
        prompt = f"Generate 10 advanced-level mock interview questions for a candidate applying for the role of '{role}'. Provide only the questions."
    else:
        return jsonify({"error": "Invalid difficulty level"})

    try:
        # Call Gemini API to generate the content
        model = genai.GenerativeModel('gemini-2.0-flash')  # Check that the model name is correct
        response = model.generate_content(prompt)
        
        # Split questions (assuming they're numbered)
        lines = response.text.strip().split('\n')
        questions = [line.strip("1234567890. ") for line in lines if line.strip()]

        # Return only the first 10 questions, in case there are more than 10
        return jsonify({ "questions": questions[:10] })
    
    except Exception as e:
        return jsonify({"error": str(e)})

if __name__ == "__main__":
    app.run(debug=True)
