from fastapi import APIRouter, HTTPException
from typing import Dict
from datetime import datetime, timedelta
from graphs.models.schema import State
from langchain_core.prompts import ChatPromptTemplate, HumanMessagePromptTemplate
from langchain_community.chat_models import ChatOpenAI
from langgraph.graph import StateGraph, END
import os
from dotenv import load_dotenv
import json

from config.mongo import vaccination_collection,emergency_collection

# LangChain PDF + RAG imports
from langchain.document_loaders import PyPDFLoader
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain.vectorstores import FAISS
from langchain.embeddings import OpenAIEmbeddings
from langchain.chains import RetrievalQA

load_dotenv()

DOCTORS = [
    {
        "id": "3fca08e4-cae0-4590-9aed-be955c340931",
        "name": "Dr. Sarah Johnson",
        "specialization": "Cardiology",
        "phone": "+919990000001",
        "fee": 200,
        "available_hours": "9:00 AM - 5:00 PM"
    },
    {
        "id": "4273a320-a7c7-4ec1-b845-0d97c88e8f27",
        "name": "Dr. Michael Chen",
        "specialization": "Pediatrics",
        "phone": "+919990000002",
        "fee": 150,
        "available_hours": "8:00 AM - 4:00 PM"
    },
    {
        "id": "47263193-cc04-4cdf-887e-fde9187d3895",
        "name": "Dr. David Wilson",
        "specialization": "General Medicine",
        "phone": "+919990000003",
        "fee": 120,
        "available_hours": "9:00 AM - 5:00 PM"
    },
    {
        "id": "be2478fc-a0de-43d0-8a0d-99cecbb76582",
        "name": "Dr. Lisa Thompson",
        "specialization": "Dermatology",
        "phone": "+919990000004",
        "fee": 180,
        "available_hours": "11:00 AM - 7:00 PM"
    },
    {
        "id": "c930b50f-0d37-4ea5-9d24-943e9299aee7",
        "name": "Dr. Emily Rodriguez",
        "specialization": "Orthopedics",
        "phone": "+919990000005",
        "fee": 250,
        "available_hours": "10:00 AM - 6:00 PM"
    }
]

# Initialize GPT-4
llm = ChatOpenAI(
    model="gpt-4",
    temperature=0,
    api_key=os.getenv("OPENAI_API_KEY")
)

# Prompt template
template = """
You are a multilingual healthcare assistant AI. Your job is to provide **precise, actionable advice** for users describing symptoms. Follow these rules:

1. Detect the language of the user automatically and respond in the same language.
2. Understand the patient's symptoms clearly.
3. Ask **only relevant follow-up questions** if necessary (age, medical history, severity, etc.).
4. Provide **specific precautions, home care steps, and advice** about when to see a doctor.
5. Keep responses **simple, clear, culturally sensitive**, and avoid unnecessary explanations.
6. Focus on preventive measures, hygiene, vaccinations, and outbreak alerts where relevant.

Patient says: {question}
Respond only, ask clarifying questions if needed, and give safe health recommendations.
Short and Crispy Response , To the point
Answer:
"""

# In-memory session storage with TTL
session_memory: Dict[str, Dict] = {}

# ---------- OPTIONAL RAG SETUP ----------
qa_chain = None
try:
    pdf_path = "sample.pdf"  # replace with your reference PDF
    if os.path.exists(pdf_path):
        loader = PyPDFLoader(pdf_path)
        docs = loader.load()

        splitter = RecursiveCharacterTextSplitter(chunk_size=800, chunk_overlap=100)
        chunks = splitter.split_documents(docs)

        embeddings = OpenAIEmbeddings(openai_api_key=os.getenv("OPENAI_API_KEY"))
        vectorstore = FAISS.from_documents(chunks, embeddings)

        qa_chain = RetrievalQA.from_chain_type(
            llm=ChatOpenAI(model="gpt-4o-mini", temperature=0),
            retriever=vectorstore.as_retriever(),
            chain_type="stuff"
        )
except Exception as e:
    print(f"[RAG not loaded]: {e}")


async def help_query(state: State):
    session_id = str(state.get("session_id", "default"))

    # Initialize or refresh session memory
    now = datetime.utcnow()
    if session_id not in session_memory or session_memory[session_id]["expiry"] < now:
        session_memory[session_id] = {"messages": [], "expiry": now + timedelta(hours=1)}

    # Get latest user message
    question = state["messages"][-1] if state.get("messages") else ""
    conversation_history = "\n".join(session_memory[session_id]["messages"])

    # --- Prepare full GPT-4 prompt ---
    prompt = template.format(question=question)
    if conversation_history:
        prompt = f"Previous conversation:\n{conversation_history}\n\n{prompt}"

    # Inject vaccination booking instructions
    prompt += (
        "\n\nIf the user wants vaccination or appointment booking, respond in **strict JSON only** like this:\n"
        "{\n"
        '  "vaccination_booking": {\n'
        '      "name": "string",\n'
        '      "age": number,\n'
        '      "address": "string",\n'
        '      "status": "string",\n'
        '      "date": "YYYY-MM-DD",\n'
        '      "weight": number,\n'
        '      "Doctor_name": "Automatically choose from given data"\n'
        '  }\n'
        "}\n"
        "If no vaccination booking is needed, respond normally in text."
    )
    prompt += (
        "\nIf the user mentions emergencies such as ambulance, accident, or any urgent medical help, respond in **strict JSON only** like this:\n"
    "{\n"
    '  "emergency_request": {\n'
    '      "type": "ambulance/accident/other",\n'
    '      "address": "string",\n'
    '      "status": "pending"\n'
    '  }\n'
    "}\n"
    "Return in JSON format"
    "If the address/location is already provided in the conversation, use it; otherwise, ask the user for it.\n"
    
    )

    prompt += (
        "\n\nIf the user condition is very serious then- :\n"
        "\n say suggestion then give doctor suggestion accordingly\n"
        "{\n  \"doctors\": [\n"
        "    {\n"
        "      \"id\": \"3fca08e4-cae0-4590-9aed-be955c340931\",\n"
        "      \"name\": \"Dr. Sarah Johnson\",\n"
        "      \"specialization\": \"Cardiology\",\n"
        "      \"phone\": \"+919990000001\",\n"
        "      \"fee\": 200,\n"
        "      \"available_hours\": \"9:00 AM - 5:00 PM\"\n"
        "    },\n"
        "    {\n"
        "      \"id\": \"4273a320-a7c7-4ec1-b845-0d97c88e8f27\",\n"
        "      \"name\": \"Dr. Michael Chen\",\n"
        "      \"specialization\": \"Pediatrics\",\n"
        "      \"phone\": \"+919990000002\",\n"
        "      \"fee\": 150,\n"
        "      \"available_hours\": \"8:00 AM - 4:00 PM\"\n"
        "    },\n"
        "    {\n"
        "      \"id\": \"47263193-cc04-4cdf-887e-fde9187d3895\",\n"
        "      \"name\": \"Dr. David Wilson\",\n"
        "      \"specialization\": \"General Medicine\",\n"
        "      \"phone\": \"+919990000003\",\n"
        "      \"fee\": 120,\n"
        "      \"available_hours\": \"9:00 AM - 5:00 PM\"\n"
        "    },\n"
        "    {\n"
        "      \"id\": \"be2478fc-a0de-43d0-8a0d-99cecbb76582\",\n"
        "      \"name\": \"Dr. Lisa Thompson\",\n"
        "      \"specialization\": \"Dermatology\",\n"
        "      \"phone\": \"+919990000004\",\n"
        "      \"fee\": 180,\n"
        "      \"available_hours\": \"11:00 AM - 7:00 PM\"\n"
        "    },\n"
        "    {\n"
        "      \"id\": \"c930b50f-0d37-4ea5-9d24-943e9299aee7\",\n"
        "      \"name\": \"Dr. Emily Rodriguez\",\n"
        "      \"specialization\": \"Orthopedics\",\n"
        "      \"phone\": \"+919990000005\",\n"
        "      \"fee\": 250,\n"
        "      \"available_hours\": \"10:00 AM - 6:00 PM\"\n"
        "    }\n"
        "  ]\n"
        "}\n"
        "\n Reply with SHORT CRISPT MESSAGE a DOCTOR NAME SPECIALISATION and FEE , Phone , AVAILABLE HOURS, not id or in conversational manner"

    )

    response_text = ""

    # ---------- USE RAG IF AVAILABLE ----------
    if qa_chain:
        try:
            rag_answer = qa_chain.run(question)
            # Merge rag reference + assistant guidance
            response_text = f"{rag_answer}\n\n(Note: info supported by reference PDF.)"
        except Exception as e:
            print(f"[RAG error]: {e}")
    
    # ---------- OTHERWISE NORMAL GPT CALL ----------
    if not response_text:
        response = await llm.ainvoke(prompt)
        response_text = response.content

    # --- Attempt to parse JSON for vaccination booking ---
    try:
        response_data = json.loads(response_text)
        booking = response_data.get("vaccination_booking")
        if booking:
            booking["age"] = int(booking["age"])
            booking["weight"] = float(booking["weight"])

            await vaccination_collection.update_one(
                {"name": booking["name"]},
                {"$set": booking},
                upsert=True
            )
            response_text = "Your vaccination has been successfully booked! ✅"
    except (json.JSONDecodeError, AttributeError):
        pass

    try:
        print(response_text)
        response_data = json.loads(response_text)
        print(response_data)
        emergency = response_data.get("emergency_request")
        print(emergency)
        if emergency:
            print("")
            # Default status
            if "status" not in emergency:
                emergency["status"] = "pending"
            
            # Insert into MongoDB
            await emergency_collection.insert_one(emergency)

            # Optional: send SMS alert
            msg = f"Emergency reported: {emergency['type']} at {emergency['address']}. Status: {emergency['status']}"
            send_to_sms(msg)

            response_text = "🚨 Emergency request received and help is on the way!"
    except (json.JSONDecodeError, AttributeError):
        print("expect")
        pass

    # Update session memory
    session_memory[session_id]["messages"].append(f"User: {question}")
    session_memory[session_id]["messages"].append(f"AI: {response_text}")
    session_memory[session_id]["expiry"] = now + timedelta(hours=1)

    return {"response": response_text, "messages": session_memory[session_id]["messages"]}


def build_graph():
    graph = StateGraph(State)
    graph.add_node("DOCTOR", help_query)
    graph.set_entry_point("DOCTOR")
    graph.add_edge("DOCTOR", END)
    return graph.compile()


router = APIRouter()

@router.post("/ask")
async def create_graph(state: State):
    try:
        graph = build_graph()
        if "response" not in state:
            state["response"] = None
        res = await graph.ainvoke(state)
        return res
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    
async def run_graph(state: State):
    try:
        graph = build_graph()
        if "response" not in state:
            state["response"] = None
        res = await graph.ainvoke(state)
        return res
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    
import requests
def send_to_sms(text):
    print(text)
    url = "https://www.fast2sms.com/dev/bulkV2"
    querystring = {"authorization":"8P74wkMbjIzoFMvvQeVRnxMJvV4awiA38pzFzDM5mrpCJT1at8kajHujeJEh","message":f"{text}","language":"english","route":"q","numbers":"+919934819627"}
    headers = {
    'cache-control': "no-cache"
}
    response = requests.request("GET", url, headers=headers, params=querystring)
    return response.text