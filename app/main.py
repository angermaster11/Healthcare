from fastapi import FastAPI, Form
from fastapi.responses import PlainTextResponse
from fastapi.middleware.cors import CORSMiddleware
from twilio.rest import Client
from twilio.twiml.messaging_response import MessagingResponse
from dotenv import load_dotenv
import os

# Load environment variables
load_dotenv()

account_sid = os.getenv("account_sid")
auth_token = os.getenv("auth_token")
twilio_number = os.getenv("twilio_number")

# Twilio client (only initialize if credentials exist)
client = None
if account_sid and auth_token:
    client = Client(account_sid, auth_token)

if client:
    try:
        message = client.messages.create(
            body="hello",
            from_=twilio_number,
            to="+919934819627"
        )
        print("Message SID:", message.sid)
    except Exception as e:
        print("Twilio send error:", e)


app = FastAPI()

# Allow all CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Home route
@app.get("/")
async def home():
    return {"message": "Hello from FastAPI"}

# SMS webhook route
@app.post("/sms")
async def sms_reply(From: str = Form(...), Body: str = Form(...)):
    query = Body.lower()
    print(query)
    if "fever" in query or "bukhar" in query:
        reply = "Drink plenty of water and take paracetamol if needed. Consult a doctor if fever persists."
    elif "cough" in query or "khansi" in query:
        reply = "For cough, drink warm water and honey. Visit health center if severe."
    else:
        reply = "Sorry, I didn’t understand. Can you ask in simple terms?"

    # Send SMS back only if Twilio client is available
    if client:
        try:
            client.messages.create(
                body=reply,
                from_=twilio_number,
                to=From
            )
        except Exception as e:
            print("Twilio send error:", e)

    # Return TwiML response
    resp = MessagingResponse()
    resp.message(reply)
    return PlainTextResponse(str(resp))



    try:
        json_match = re.search(r"\{.*\"vaccination_booking\".*\}", response_text, re.DOTALL)
        if json_match:
            response_json_str = json_match.group()
            response_data = json.loads(response_json_str)
            booking = response_data.get("vaccination_booking")
            if booking:
                booking["patient_id"] = str(uuid4())
                booking["patient_age"] = int(booking.get("patient_age", 0))
                booking["patient_weight"] = float(booking.get("patient_weight", 0.0))
                now_iso = datetime.utcnow().isoformat()

                # Set timestamps
                booking["created_at"] = now_iso
                booking["updated_at"] = now_iso

                # Assign doctor if placeholder
                if booking.get("doctor_id", "").startswith("choose"):
                    least_fee_doctor = min(DOCTORS, key=lambda d: d["fee"])
                    booking["doctor_id"] = least_fee_doctor["id"]

                # Insert into Supabase appointment table
                supabase.table("appointment").insert(booking).execute()
                response_text = "✅ Your vaccination appointment has been successfully booked!"
    except Exception as e:
        print(f"[Error saving appointment]: {e}")


