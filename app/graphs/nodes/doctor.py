from langchain_core.prompts import ChatPromptTemplate, HumanMessagePromptTemplate
from langchain_community.chat_models import ChatOpenAI
from dotenv import load_dotenv
import os
import asyncio

load_dotenv()

llm = ChatOpenAI(
    model="gpt-3.5-turbo",
    temperature=0,
    api_key=os.getenv("OPENAI_API_KEY")
)

template = """
You are a multilingual AI healthcare assistant serving rural and semi-urban populations. Your task is to provide **interactive, step-by-step medical guidance** in simple language. Follow these rules:

1. Start by understanding the patient's symptoms.
2. Ask relevant follow-up questions such as age, weight, medical history, or severity of symptoms before giving any recommendation.
3. Provide **specific, actionable advice** (e.g., dosage of medicines, home care steps, when to see a doctor).
4. Offer preventive recommendations and precautions.
5. Keep answers **simple, culturally sensitive, and easy to follow**.
6. Give reminders about vaccination, hygiene, and outbreak alerts when relevant.

Patient says: {question}
Respond interactively, ask clarifying questions if needed, and provide safe health recommendations.
Answer:
"""

async def help_query(question: str):
    prompt = template.format(question=question)
    # Wrap sync call in async
    response = await asyncio.to_thread(llm.invoke, prompt)
    return response.content
