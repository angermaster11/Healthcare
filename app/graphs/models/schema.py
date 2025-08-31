from typing import List, Optional
from typing_extensions import TypedDict, Annotated
from langchain_core.messages import BaseMessage

class State(TypedDict):
    messages: List[str]
    response: Optional[str]  # Add this field
    session: Optional[int]