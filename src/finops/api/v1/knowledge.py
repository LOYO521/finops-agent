"""知识库接口（specs/003-api-contract.md §5）。"""

from __future__ import annotations

from fastapi import APIRouter, File, Form, Path, Query, UploadFile, status

from finops.composition.container import knowledge_service
from finops.schemas.knowledge import (
    KnowledgeAskIn,
    KnowledgeAskOut,
    KnowledgeCatalogOut,
    KnowledgeDeleteOut,
    KnowledgeDocumentDeleteOut,
    KnowledgeDocumentsOut,
    KnowledgeRebuildAcceptedOut,
    KnowledgeSearchIn,
    KnowledgeSearchOut,
    KnowledgeTaskOut,
    KnowledgeUploadOut,
)
from finops.schemas.tags import JobAcceptedOut

router = APIRouter(prefix="/knowledge", tags=["knowledge"])


@router.post("/search", response_model=KnowledgeSearchOut)
async def search_knowledge(payload: KnowledgeSearchIn) -> KnowledgeSearchOut:
    filters = payload.filters.as_filter_dict() if payload.filters else None
    return await knowledge_service().search(
        payload.query, top_k=payload.top_k, filters=filters
    )


@router.post("/ask", response_model=KnowledgeAskOut)
async def ask_knowledge(payload: KnowledgeAskIn) -> KnowledgeAskOut:
    filters = payload.filters.as_filter_dict() if payload.filters else None
    return await knowledge_service().ask(
        payload.question, top_k=payload.top_k, filters=filters
    )


@router.post("/reindex", response_model=JobAcceptedOut, status_code=status.HTTP_202_ACCEPTED)
async def reindex_knowledge() -> JobAcceptedOut:
    job_id = await knowledge_service().reindex()
    return JobAcceptedOut(job_id=job_id)


@router.post(
    "/rebuild",
    response_model=KnowledgeRebuildAcceptedOut,
    status_code=status.HTTP_202_ACCEPTED,
)
async def rebuild_knowledge() -> KnowledgeRebuildAcceptedOut:
    return await knowledge_service().rebuild()


@router.get("/tasks/{task_id}", response_model=KnowledgeTaskOut)
async def get_knowledge_task(
    task_id: str = Path(min_length=1, max_length=64),
) -> KnowledgeTaskOut:
    return await knowledge_service().get_task(task_id)


@router.get("/list", response_model=KnowledgeCatalogOut)
async def list_knowledge_catalog(
    category: str | None = Query(default=None, max_length=64),
) -> KnowledgeCatalogOut:
    return await knowledge_service().list_documents(category)


@router.post(
    "/upload",
    response_model=KnowledgeUploadOut,
    status_code=status.HTTP_201_CREATED,
)
async def upload_knowledge(
    file: UploadFile = File(...),
    category: str | None = Form(default=None),
    product: str | None = Form(default=None),
    phase: str | None = Form(default=None),
    tags: str | None = Form(default=None),
) -> KnowledgeUploadOut:
    content = await file.read()
    metadata: dict[str, object] = {}
    for key, value in (
        ("category", category),
        ("product", product),
        ("phase", phase),
    ):
        if value and value.strip():
            metadata[key] = value.strip()
    if tags and tags.strip():
        parsed_tags = [
            item.strip()
            for item in tags.replace("，", ",").split(",")
            if item.strip()
        ]
        if parsed_tags:
            metadata["tags"] = parsed_tags
    return await knowledge_service().upload_document(
        file.filename or "", content, metadata=metadata or None
    )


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


@router.delete("/{doc_id}", response_model=KnowledgeDocumentDeleteOut)
async def delete_knowledge_by_doc_id(
    doc_id: str = Path(min_length=1, max_length=64),
) -> KnowledgeDocumentDeleteOut:
    return await knowledge_service().delete_document_by_id(doc_id)
