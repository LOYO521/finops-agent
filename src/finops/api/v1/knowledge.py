"""知识库接口（specs/003-api-contract.md §5）。"""

from __future__ import annotations

from fastapi import APIRouter, File, Query, UploadFile, status

from finops.composition.container import knowledge_service
from finops.schemas.knowledge import (
    KnowledgeAskIn,
    KnowledgeAskOut,
    KnowledgeDeleteOut,
    KnowledgeDocumentsOut,
    KnowledgeSearchIn,
    KnowledgeSearchOut,
    KnowledgeUploadOut,
)
from finops.schemas.tags import JobAcceptedOut

router = APIRouter(prefix="/knowledge", tags=["knowledge"])


@router.post("/search", response_model=KnowledgeSearchOut)
async def search_knowledge(payload: KnowledgeSearchIn) -> KnowledgeSearchOut:
    return await knowledge_service().search(payload.query, top_k=payload.top_k)


@router.post("/ask", response_model=KnowledgeAskOut)
async def ask_knowledge(payload: KnowledgeAskIn) -> KnowledgeAskOut:
    return await knowledge_service().ask(payload.question, top_k=payload.top_k)


@router.post("/reindex", response_model=JobAcceptedOut, status_code=status.HTTP_202_ACCEPTED)
async def reindex_knowledge() -> JobAcceptedOut:
    job_id = await knowledge_service().reindex()
    return JobAcceptedOut(job_id=job_id)


@router.get("/documents", response_model=KnowledgeDocumentsOut)
async def list_knowledge_documents() -> KnowledgeDocumentsOut:
    return await knowledge_service().documents()


@router.post(
    "/documents",
    response_model=KnowledgeUploadOut,
    status_code=status.HTTP_201_CREATED,
)
async def upload_knowledge_document(file: UploadFile = File(...)) -> KnowledgeUploadOut:
    content = await file.read()
    return await knowledge_service().upload_document(file.filename or "", content)


@router.delete("/documents", response_model=KnowledgeDeleteOut)
async def delete_knowledge_document(
    source: str = Query(min_length=1, max_length=512),
) -> KnowledgeDeleteOut:
    return await knowledge_service().delete_document(source)
