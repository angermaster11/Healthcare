from fastapi import FastAPI
import requests

app = FastAPI()

AUTH_KEY = "466654AhL0ZXiyE68b15743P1"
SENDER_ID = "MSGIND"  # registered sender ID
ROUTE = "4"           # transactional route

def send_sms(number: str, message: str):
    url = "https://api.msg91.com/api/v5/flow/"
    headers = {
        "accept": "application/json",
        "authkey": AUTH_KEY,
        "content-type": "application/json"
    }
    payload = {
        "flow_id": "YOUR_REGISTERED_TEMPLATE_ID",  # from DLT
        "sender": SENDER_ID,
        "recipients": [
            {
                "mobiles": number,
                "message": message
            }
        ]
    }
    response = requests.post(url, json=payload, headers=headers)
    return response.json()

@app.get("/send")
def send_message(number: str, text: str):
    result = send_sms(number, text)
    return {"status": "sent", "result": result}
