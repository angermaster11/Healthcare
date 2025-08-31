from fastapi import FastAPI, File, UploadFile,APIRouter
from fastapi.responses import JSONResponse
import openai
import os
from dotenv import load_dotenv
from io import BytesIO


load_dotenv()
openai.api_key = os.getenv("OPENAI_API_KEY")

router = APIRouter()

@router.post("/transcribe")
async def transcribe(file: UploadFile = File(...)):
    try:
        audio_bytes = await file.read()
        audio_file = BytesIO(audio_bytes)
        audio_file.name = file.filename  # important for OpenAI API

        transcript = openai.audio.transcriptions.create(
            model="whisper-1",
            file=audio_file
        )

        return JSONResponse({"text": transcript.text})

    except Exception as e:
        return JSONResponse({"error": str(e)}, status_code=500)
