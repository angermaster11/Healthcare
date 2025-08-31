from fastapi import FastAPI, UploadFile, File, Form, HTTPException,APIRouter
from fastapi.responses import JSONResponse
import base64
import os
from dotenv import load_dotenv
from groq import Groq
import cloudinary
import cloudinary.uploader

load_dotenv()

router = APIRouter()
# Configure Cloudinary
cloudinary.config(
    cloud_name=os.getenv("CLOUDINARY_CLOUD_NAME"),
    api_key=os.getenv("CLOUDINARY_API_KEY"),
    api_secret=os.getenv("CLOUDINARY_API_SECRET"),
)

app = FastAPI()

def encode_image(file):
    return base64.b64encode(file.read()).decode("utf-8")

def analyze_image_with_query(query, model, encoded_image=None):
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
async def chat_endpoint(
    message: str = Form(None),
    file: UploadFile = File(None)
):
    if not message and not file:
        raise HTTPException(status_code=400, detail="Either message or image is required.")
    
    encoded_image = None
    
    if file:
        try:
            encoded_image = encode_image(file.file)
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Image processing error: {str(e)}")
    
    response = analyze_image_with_query(
        query=message or "",
        model="meta-llama/llama-4-scout-17b-16e-instruct",
        encoded_image=encoded_image
    )
    
    return JSONResponse({"response": response})
