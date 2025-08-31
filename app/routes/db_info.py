from fastapi import APIRouter, HTTPException, FastAPI, Request
from config.mongo import vaccination_collection,emergency_collection
router = APIRouter()


def serialize_doc(doc):
    """Convert MongoDB ObjectId to string"""
    doc["_id"] = str(doc["_id"])
    return doc

@router.get("/db_info")
async def get_db_info(request: Request):
    try:
        db_info = await vaccination_collection.find().to_list(length=100)
        db_info = [serialize_doc(doc) for doc in db_info]  # Convert ObjectIds
        return {"db_info": db_info}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
@router.get("/emergency")
async def get_emergency_info(request: Request):
    try:
        db_info = await emergency_collection.find().to_list(length=100)
        db_info = [serialize_doc(doc) for doc in db_info]  # Convert ObjectIds
        return {"db_info": db_info}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))