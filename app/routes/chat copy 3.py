from fastapi import FastAPI, UploadFile, File, Form, HTTPException, APIRouter, Request
from fastapi.responses import JSONResponse
import base64
import os
from dotenv import load_dotenv
from groq import Groq
import cloudinary
import cloudinary.uploader
from typing import Optional
import uuid

load_dotenv()

router = APIRouter()

# Configure Cloudinary
cloudinary.config(
    cloud_name=os.getenv("CLOUDINARY_CLOUD_NAME"),
    api_key=os.getenv("CLOUDINARY_API_KEY"),
    api_secret=os.getenv("CLOUDINARY_API_SECRET"),
)

app = FastAPI(
    title="Rural Healthcare AI Chatbot",
    description="A multilingual AI chatbot to educate rural and semi-urban populations "
                "about preventive healthcare, disease symptoms, and vaccination schedules "
                "with real-time outbreak alerts.",
    version="1.1"
)

# In-memory memory storage: {session_id: [list of past messages]}
chat_memory = {}
MAX_MEMORY = 10  # Keep only last 10 exchanges per session


def encode_image(file):
    return base64.b64encode(file.read()).decode("utf-8")


def analyze_health_query(query, model, encoded_image=None):
    client = Groq(api_key=os.getenv("GROQ_API_KEY"))

    content_list = [{"type": "text", "text": query}] if query else []

    if encoded_image:
        content_list.append({
            "type": "image_url",
            "image_url": {"url": f"data:image/jpeg;base64,{encoded_image}"}
        })

    messages = [{"role": "user", "content": content_list}]

    try:
        chat_completion = client.chat.completions.create(
            model=model,
            messages=messages
        )
        return chat_completion.choices[0].message.content
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Groq API Error: {e}")


@router.post("/chat")
async def healthcare_chat(
    request: Request,
    session_id: Optional[str] = Form(None, description="Session ID to maintain conversation memory"),
    message: str = Form(None, description="Text message or health query from the user"),
    file: UploadFile = File(None, description="Optional image related to symptoms or condition")
):
    # Generate a new session_id if not provided
    if not session_id:
        session_id = str(uuid.uuid4())

    # Ensure memory exists for this session
    if session_id not in chat_memory:
        chat_memory[session_id] = []

    if not message and not file:
        raise HTTPException(status_code=400, detail="Either message or image is required.")

    encoded_image = None
    if file:
        try:
            encoded_image = encode_image(file.file)
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Image processing error: {str(e)}")

    # Retrieve past conversation
    past_messages = chat_memory.get(session_id, [])

    # Prepend instructions for Groq AI
    prompt_prefix = (
        "You are a multilingual healthcare assistant for rural and semi-urban populations. "
        "Provide easy-to-understand information about preventive healthcare, disease symptoms, "
        "vaccination schedules, and real-time outbreak alerts. Translate your responses into "
        "the user's preferred language if needed. Respond in a friendly and simple tone suitable "
        "for users with limited medical knowledge. Short and Crisp.\n\n"
    )

    # Include past conversation for context
    conversation_context = "\n".join(past_messages) + ("\n" if past_messages else "")
    user_query = prompt_prefix + conversation_context + (message or "Please analyze the uploaded image for health insights.")

    # Analyze query with Groq
    response = analyze_health_query(
        query=user_query,
        model="meta-llama/llama-4-scout-17b-16e-instruct",
        encoded_image=encoded_image
    )

    # Update memory
    if message:
        chat_memory[session_id].append(f"User: {message}")
    elif file:
        chat_memory[session_id].append("User uploaded an image for analysis.")

    chat_memory[session_id].append(f"AI: {response}")

    # Keep only last N exchanges to avoid memory bloat
    chat_memory[session_id] = chat_memory[session_id][-MAX_MEMORY:]

    return JSONResponse({
        "session_id": session_id,
        "response": response
    })



