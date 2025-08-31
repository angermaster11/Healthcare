from fastapi import APIRouter, HTTPException
from typing import List, Optional
from typing_extensions import TypedDict, Annotated
from dotenv import load_dotenv
from graphs.models.schema import State
import os
import asyncio

from langchain_core.prompts import ChatPromptTemplate, HumanMessagePromptTemplate
from langchain_community.chat_models import ChatOpenAI
from langgraph.graph import StateGraph, END

load_dotenv()

# Initialize GPT-4
llm = ChatOpenAI(
    model="gpt-4",
    temperature=0,
    api_key=os.getenv("OPENAI_API_KEY")
)

# Improved prompt template
template = """
You are a multilingual healthcare assistant AI. Your job is to provide **precise, actionable advice** for users describing symptoms. Follow these rules:

1. Detect the language of the user automatically and respond in the same language.
2. Understand the patient's symptoms clearly.
3. Ask **only relevant follow-up questions** if necessary (age, medical history, severity, etc.).
4. Provide **specific precautions, home care steps, and advice** about when to see a doctor.
5. Keep responses **simple, clear, culturally sensitive**, and avoid unnecessary explanations.
6. Focus on preventive measures, hygiene, vaccinations, and outbreak alerts where relevant.

Patient says: {question}
Respond interactively, ask clarifying questions if needed, and give safe health recommendations.
Answer:
"""

async def help_query(state: State):
    question = state["messages"][-1] if state["messages"] else ""
    prompt = template.format(question=question)
    response = await llm.ainvoke(prompt)
    # Return a dict that properly updates the state
    return {"response": response.content, "messages": state["messages"] + [response.content]}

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
