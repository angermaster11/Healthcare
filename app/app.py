from fastapi import FastAPI, Form
from fastapi.responses import PlainTextResponse
from fastapi.middleware.cors import CORSMiddleware
from twilio.rest import Client
from twilio.twiml.messaging_response import MessagingResponse
from dotenv import load_dotenv
from routes.graph import router as graph_router,send_to_sms
from routes.chat import router as chat_router
from routes.transcribe import router as transcribe_router
from routes.videocall import router as videocall_router
from routes.db_info import router as db_info_router
from routes.graph import run_graph
import os

load_dotenv()

account_sid = os.getenv("account_sid")
auth_token = os.getenv("auth_token")
twilio_number = os.getenv("twilio_number")  

client = None
if account_sid and auth_token:
    client = Client(account_sid, auth_token)

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(graph_router, prefix="/api")
app.include_router(chat_router, prefix="/api")
app.include_router(transcribe_router, prefix="/api")
app.include_router(db_info_router, prefix="/api")
app.include_router(videocall_router)

# Home route
@app.get("/")
async def home():
    res = await run_graph({
  "messages": ["i have  high fever "],
  "response": None,
  "session": 1231
})
    return {"message": res.get("response", "Hello! How can I assist you today?")}


@app.post("/sms")
async def sms_reply(From: str = Form(...), Body: str = Form(...)):
    query = Body.lower()
    res = await run_graph({
        "messages": [query],
        "response": None,
        "session": 1231
    })
    print(res.get("response", "Sorry, I didn’t understand. Can you ask in simple terms?"))
    reply = res.get("response", "Sorry, I didn’t understand. Can you ask in simple terms?")
    res = send_to_sms(reply)
    print("SMS API response:", res)
    # if "fever" in query or "bukhar" in query:
    #     reply = "Drink plenty of water and take paracetamol if needed. Consult a doctor if fever persists."
    # elif "cough" in query or "khansi" in query:
    #     reply = "For cough, drink warm water and honey. Visit health center if severe."
    # else:
    #     reply = "Sorry, I didn’t understand. Can you ask in simple terms?"

    # if client:
    #     try:
    #         client.messages.create(
    #             body=reply,
    #             from_=twilio_number,  
    #             to=From
    #         )
    #     except Exception as e:
    #         print("Twilio send error:", e)

    resp = MessagingResponse()
    resp.message(reply)
    return PlainTextResponse(str(resp))


@app.post("/whatsapp")
async def whatsapp_reply(From: str = Form(...), Body: str = Form(...)):
    query = Body.lower()
    res = await run_graph({
        "messages": [query],
        "response": None,
        "session": 1231
    })

    reply = res.get("response", "Sorry, I didn’t understand. Can you ask in simple terms?")

    try:
        client.messages.create(
            body=reply,
            from_="whatsapp:" + "+18666069479",
            to="whatsapp:" + From
        )
    except Exception as e:
        print("Twilio WhatsApp send error:", e)

    return PlainTextResponse(reply)