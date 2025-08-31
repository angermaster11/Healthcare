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

from config.mongo import vaccination_collection  

# LangChain PDF + RAG imports
from langchain.document_loaders import PyPDFLoader
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain.vectorstores import FAISS
from langchain.embeddings import OpenAIEmbeddings
from langchain.chains import RetrievalQA

load_dotenv()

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
        "\n\nIf the user wants vaccination booking, respond in **strict JSON only** like this:\n"
        "{\n"
        '  "vaccination_booking": {\n'
        '      "name": "string",\n'
        '      "age": number,\n'
        '      "address": "string",\n'
        '      "status": "string",\n'
        '      "date": "YYYY-MM-DD",\n'
        '      "weight": number\n'
        '  }\n'
        "}\n"
        "If no vaccination booking is needed, respond normally in text."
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
    url = "https://www.fast2sms.com/dev/bulkV2"
    querystring = {"authorization":"8P74wkMbjIzoFMvvQeVRnxMJvV4awiA38pzFzDM5mrpCJT1at8kajHujeJEh","message":f"{text}","language":"english","route":"q","numbers":"+919934819627"}
    headers = {
    'cache-control': "no-cache"
}
    response = requests.request("GET", url, headers=headers, params=querystring)
    return response.text