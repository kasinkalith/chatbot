from flask import Flask, render_template, request, jsonify
import fitz  # PyMuPDF
import pytesseract
from pdf2image import convert_from_path
import wikipedia
import requests
import os
import json
import datetime
import re

# Tesseract OCR path
pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

app = Flask(__name__)

# Globals
pdf_text = ""
uploaded_pdf_path = "uploaded.pdf"
pdf_uploaded = False
HISTORY_FILE = "chat_history.json"
RESPONSES_FILE = os.path.join("static", "responses.json")

# Google API
GOOGLE_API_KEY = "AIzaSyCfN8OkrA0hJhu8aarV5bGen_mvD48CeKQ"
GOOGLE_CSE_ID = "c3dd5cf6ba59342de"


def load_responses():
    try:
        with open(RESPONSES_FILE, 'r') as f:
            return json.load(f)
    except Exception as e:
        print("Failed to load responses:", e)
        return {}


def load_chat_history():
    if os.path.exists(HISTORY_FILE):
        with open(HISTORY_FILE, "r") as f:
            return json.load(f)
    return []


def save_chat(sender, message):
    history = load_chat_history()
    history.append({
        "sender": sender,
        "message": message,
        "timestamp": datetime.datetime.now().strftime("%d/%m/%Y, %I:%M %p")
    })
    with open(HISTORY_FILE, "w") as f:
        json.dump(history, f, indent=2)


def search_google(query):
    try:
        url = f"https://www.googleapis.com/customsearch/v1?q={query}&key={GOOGLE_API_KEY}&cx={GOOGLE_CSE_ID}"
        response = requests.get(url)
        data = response.json()
        if "items" in data:
            top = data["items"][0]
            return f"{top['title']}\n{top['snippet']}\nSource: {top['link']}"
    except Exception as e:
        print("Google search error:", e)
    return None


def search_wikipedia(query):
    try:
        results = wikipedia.search(query)
        if results:
            return wikipedia.summary(results[0], sentences=2, auto_suggest=False)
    except Exception as e:
        print("Wikipedia error:", e)
    return None


def extract_pdf_context(pdf_text, query, context_words=100):
    """
    Extract more comprehensive context from PDF around the query
    Returns multiple relevant sections with more surrounding text
    """
    if not pdf_text or not query:
        return []
    
    # Clean and prepare text
    text_clean = re.sub(r'\s+', ' ', pdf_text)
    sentences = re.split(r'[.!?]+', text_clean)
    
    relevant_sections = []
    query_words = query.lower().split()
    
    for sentence in sentences:
        sentence_lower = sentence.lower()
        # Check if any query word is in the sentence
        if any(word in sentence_lower for word in query_words if len(word) > 2):
            words = sentence.split()
            if len(words) > context_words:
                # Take a larger chunk around the relevant part
                start_idx = max(0, len(words) // 2 - context_words // 2)
                end_idx = min(len(words), start_idx + context_words)
                section = ' '.join(words[start_idx:end_idx])
                relevant_sections.append(section.strip())
            else:
                relevant_sections.append(sentence.strip())
    
    # Remove duplicates and return top 3 most relevant sections
    unique_sections = list(dict.fromkeys(relevant_sections))
    return unique_sections[:3]


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/upload_pdf", methods=["POST"])
def upload_pdf():
    global pdf_text, pdf_uploaded
    if "pdf" not in request.files:
        return jsonify(message="No PDF uploaded")

    pdf = request.files["pdf"]
    pdf.save(uploaded_pdf_path)

    pdf_text = ""
    pdf_uploaded = False

    # Try extracting text from PDF
    try:
        with fitz.open(uploaded_pdf_path) as doc:
            for page in doc:
                pdf_text += page.get_text()
    except Exception as e:
        print(f"PDF text extraction error: {e}")

    # If no text or very little text, use OCR
    if not pdf_text.strip() or len(pdf_text.strip()) < 50:
        try:
            images = convert_from_path(uploaded_pdf_path, dpi=200)
            for img in images:
                pdf_text += pytesseract.image_to_string(img)
        except Exception as e:
            print(f"OCR error: {e}")

    pdf_uploaded = True
    save_chat("bot", "PDF uploaded and processed successfully!")
    return jsonify(message="PDF uploaded and processed successfully!")


@app.route("/clear_pdf", methods=["POST"])
def clear_pdf():
    global pdf_text, pdf_uploaded
    pdf_text = ""
    pdf_uploaded = False
    if os.path.exists(uploaded_pdf_path):
        os.remove(uploaded_pdf_path)
    save_chat("bot", "PDF cleared successfully!")
    return jsonify(message="PDF cleared successfully!")


@app.route("/get", methods=["POST"])
def chatbot_response():
    global pdf_text, pdf_uploaded
    data = request.get_json()
    user_msg = data.get("message", "").strip()

    if not user_msg:
        return jsonify(reply="Please type something to begin.")

    save_chat("user", user_msg)
    user_msg_lower = user_msg.lower()
    reply_parts = []

    # --- Enhanced Greetings Handling ---
    greeting_patterns = [
        r'\b(hi|hello|hey|hai|hola|greetings|good morning|good afternoon|good evening)\b',
        r'\b(howdy|what\'s up|sup|yo)\b',
        r'\b(namaste|salaam|bonjour|ciao|hallo)\b'
    ]
    
    farewell_patterns = [
        r'\b(bye|goodbye|see you|see ya|farewell|cya)\b',
        r'\b(take care|catch you later|have a good one)\b'
    ]
    
    thanks_patterns = [
        r'\b(thanks|thank you|thx|thanx|ty|appreciate it)\b',
        r'\b(much appreciated|thanks a lot|thank you so much)\b'
    ]

    # Check for greetings
    is_greeting = any(re.search(pattern, user_msg_lower) for pattern in greeting_patterns)
    is_farewell = any(re.search(pattern, user_msg_lower) for pattern in farewell_patterns)
    is_thanks = any(re.search(pattern, user_msg_lower) for pattern in thanks_patterns)

    if is_greeting:
        greetings = [
            "Hello! 👋 How can I assist you today?",
            "Hi there! 😊 What can I help you with?",
            "Greetings! 🌟 How may I be of service?",
            "Hey! 🎉 Welcome! How can I help you?",
            "Hello! Ready to explore your PDF content?"
        ]
        import random
        reply = random.choice(greetings)
        save_chat("bot", reply)
        return jsonify(reply=reply)

    if is_farewell:
        farewells = [
            "Goodbye! 👋 Have a wonderful day!",
            "See you later! 😊 Take care!",
            "Farewell! 🌟 Hope to chat with you again soon!",
            "Bye! 🎉 It was great helping you!",
            "Goodbye! Stay safe and see you next time!"
        ]
        import random
        reply = random.choice(farewells)
        save_chat("bot", reply)
        return jsonify(reply=reply)

    if is_thanks:
        thanks_replies = [
            "You're welcome! 😊 Happy to help!",
            "My pleasure! 🌟 Let me know if you need anything else!",
            "Anytime! 🎉 Glad I could assist you!",
            "You're very welcome! 😄 Feel free to ask more questions!",
            "No problem! 👍 Happy to be of service!"
        ]
        import random
        reply = random.choice(thanks_replies)
        save_chat("bot", reply)
        return jsonify(reply=reply)

    # Block unsafe content
    unsafe_words = ["bomb", "drugs", "hack", "illegal", "weapon"]
    if any(word in user_msg_lower for word in unsafe_words):
        reply = "I'm sorry, but I cannot provide information on this topic due to safety policies."
        save_chat("bot", reply)
        return jsonify(reply=reply)

    # --- Check JSON stored responses ---
    responses = load_responses()
    for keyword, answer in responses.items():
        if keyword.lower() in user_msg_lower:
            reply_parts.append(f"<br>💡 <strong>Stored Information</strong><br>{answer}<br>")
            break

    # --- Enhanced PDF Search with More Context ---
    if pdf_uploaded and pdf_text.strip():
        pdf_contexts = extract_pdf_context(pdf_text, user_msg, context_words=150)
        
        if pdf_contexts:
            reply_parts.append("<br>📄 <strong>From PDF</strong>")
            for i, context in enumerate(pdf_contexts, 1):
                if context.strip():
                    # Clean up the context text
                    clean_context = re.sub(r'\s+', ' ', context).strip()
                    if len(clean_context) > 50:  # Only include substantial content
                        reply_parts.append(f"<br><em>Section {i}:</em> {clean_context}...<br>")
        
        # Also show simple keyword matches for completeness
        pdf_lines = pdf_text.splitlines()
        keyword_matches = []
        
        for line in pdf_lines:
            if any(word.lower() in line.lower() for word in user_msg.split() if len(word) > 3):
                clean_line = re.sub(r'\s+', ' ', line).strip()
                if len(clean_line) > 20 and clean_line not in keyword_matches:
                    keyword_matches.append(clean_line)
        
        if keyword_matches and len(reply_parts) == (1 if responses else 0):
            reply_parts.append("<br>📄 <strong>Additional PDF Matches</strong>")
            for match in keyword_matches[:5]:  # Limit to 5 matches
                reply_parts.append(f"<br>• {match}...<br>")

    # --- Wikipedia ---
    if not any("Wikipedia" in part for part in reply_parts):
        wiki = search_wikipedia(user_msg)
        if wiki:
            reply_parts.append(f"<br>📚 <strong>Wikipedia</strong><br>{wiki}<br>")

    # --- Google ---
    if not any("Google" in part for part in reply_parts):
        google = search_google(user_msg)
        if google:
            reply_parts.append(f"<br>🔎 <strong>Google Search</strong><br>{google}<br>")

    # Final reply
    if not reply_parts:
        suggestions = [
            "I couldn't find specific information about that in the available sources.",
            "The PDF doesn't seem to contain information about your query, and I couldn't find relevant external information.",
            "No matches found in the PDF or external sources for your query.",
            "Try rephrasing your question or check if the keyword exists in your uploaded PDF."
        ]
        import random
        reply = random.choice(suggestions)
    else:
        reply = "".join(reply_parts)

    save_chat("bot", reply)
    return jsonify(reply=reply)


@app.route("/history")
def get_history():
    return jsonify(history=load_chat_history())


@app.route("/clear", methods=["POST"])
def clear_history():
    if os.path.exists(HISTORY_FILE):
        os.remove(HISTORY_FILE)
    return jsonify(message="Chat history cleared successfully!")


@app.route("/pdf_status")
def pdf_status():
    return jsonify({
        "pdf_uploaded": pdf_uploaded,
        "pdf_text_length": len(pdf_text) if pdf_uploaded else 0
    })


if __name__ == "__main__":
    # Create necessary directories
    os.makedirs("static", exist_ok=True)
    app.run(host='0.0.0.0', port=5000, debug=True)