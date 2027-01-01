import logging
import os
from functools import lru_cache
from typing import Annotated

from dotenv import load_dotenv
from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from langchain_core.exceptions import OutputParserException
from langchain_openai import ChatOpenAI
from openai import APIError
from pydantic import SecretStr

from app import live_demo
from app.agents.langgraph_agent import run_investigation
from app.auth import require_api_key
from app.clients.eric import (
    EricAPIError,
    EricInvalidResponseError,
    EricTimeoutError,
    EricUnavailableError,
)
from app.factories import get_embedding_provider
from app.logging_config import configure_logging
from app.models.ai_use_case_assessment import AIUseCaseAssessment
from app.models.ai_use_case_submission import AIUseCaseSubmission
from app.models.assessment import VendorSecurityAssessment
from app.models.document import DocumentResponse
from app.models.vendor import VendorCreate, VendorResponse
from app.repositories.postgres_document import PostgresDocumentRepository
from app.repositories.postgres_document_chunk import PostgresDocumentChunkRepository
from app.repositories.postgres_vendor import PostgresVendorRepository
from app.services.ai_use_case_assessment import (
    AIUseCaseAssessmentService,
    build_assessment_prompt,
)
from app.services.document import DocumentService
from app.services.ingestion import IngestionService
from app.services.pdf_parser import parse_pdf
from app.services.vendor import VendorService
from app.storage.local_file_storage import LocalFileStorage

load_dotenv()

configure_logging()

logger = logging.getLogger(__name__)


app = FastAPI(title="AI Investigation Platform")

# Every endpoint added to this router requires the API key.
# Only the health check and the live demo stay open. The demo has its own limits.
router = APIRouter(dependencies=[Depends(require_api_key)])

# Browsers only let a page read our answers if its address is listed here.
app.add_middleware(
    CORSMiddleware,
    allow_origins=live_demo.PAGE_ADDRESSES,
    allow_methods=["POST"],
)


@app.exception_handler(Exception)
async def unexpected_exception_handler(
    request: Request,
    exc: Exception,
) -> JSONResponse:
    logger.exception(
        "Unhandled application error: method=%s path=%s",
        request.method,
        request.url.path,
    )

    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"},
    )


@lru_cache(maxsize=1)
def get_vendor_service() -> VendorService:
    database_url = os.environ["DATABASE_URL"]
    repository = PostgresVendorRepository(database_url)
    return VendorService(repository)


@lru_cache(maxsize=1)
def get_document_service() -> DocumentService:
    database_url = os.environ["DATABASE_URL"]

    document_repository = PostgresDocumentRepository(database_url)
    chunk_repository = PostgresDocumentChunkRepository(database_url)
    file_storage = LocalFileStorage("uploads")

    embedding_provider = get_embedding_provider()

    ingestion_service = IngestionService(
        embedder=embedding_provider,
        parser=parse_pdf,
        chunk_repository=chunk_repository,
        chunk_size=1000,
        overlap=200,
    )

    return DocumentService(
        document_repository,
        file_storage,
        ingestion_service,
    )


@lru_cache(maxsize=1)
def get_ai_use_case_assessment_service() -> AIUseCaseAssessmentService:
    api_key = os.environ["OPENAI_API_KEY"]

    assessment_model = ChatOpenAI(
        model="gpt-5.4-mini-2026-03-17",
        api_key=SecretStr(api_key),
    ).with_structured_output(AIUseCaseAssessment)

    prompt = build_assessment_prompt()

    return AIUseCaseAssessmentService(
        assessment_model=assessment_model,
        prompt=prompt,
    )


@app.get("/health")
def health_check():
    return {"status": "ok"}


@router.post("/api/v1/vendors", response_model=VendorResponse)
def create_vendor(
    vendor: VendorCreate,
    vendor_service: Annotated[VendorService, Depends(get_vendor_service)],
) -> VendorResponse:
    return vendor_service.create_vendor(vendor)


@router.get("/api/v1/vendors/{vendor_id}", response_model=VendorResponse)
def get_vendor(
    vendor_id: str,
    vendor_service: Annotated[VendorService, Depends(get_vendor_service)],
) -> VendorResponse:
    return vendor_service.get_vendor(vendor_id)


@router.post("/api/v1/vendors/{vendor_id}/documents", response_model=DocumentResponse)
def create_document(
    vendor_id: str,
    file: UploadFile,
    vendor_service: Annotated[VendorService, Depends(get_vendor_service)],
    document_service: Annotated[DocumentService, Depends(get_document_service)],
) -> DocumentResponse:
    if file.filename is None:
        raise HTTPException(status_code=400, detail="Filename is required")

    if file.content_type is None:
        raise HTTPException(status_code=400, detail="Content type is required")

    content = file.file.read()

    vendor_service.get_vendor(vendor_id)

    return document_service.create_document(
        vendor_id=vendor_id,
        filename=file.filename,
        content_type=file.content_type,
        content=content,
        document_type="vendor_evidence",
    )


@router.post("/api/v1/company-documents", response_model=DocumentResponse)
def create_company_document(
    file: UploadFile,
    document_service: Annotated[DocumentService, Depends(get_document_service)],
) -> DocumentResponse:
    if file.filename is None:
        raise HTTPException(status_code=400, detail="Filename is required")

    if file.content_type is None:
        raise HTTPException(status_code=400, detail="Content type is required")

    content = file.file.read()

    return document_service.create_document(
        vendor_id=None,
        filename=file.filename,
        content_type=file.content_type,
        content=content,
        document_type="company_requirement",
    )


@router.get(
    "/api/v1/vendors/{vendor_id}/documents/{document_id}",
    response_model=DocumentResponse,
)
def get_document(
    vendor_id: str,
    document_id: str,
    document_service: Annotated[DocumentService, Depends(get_document_service)],
) -> DocumentResponse:
    return document_service.get_document(document_id)


@router.post("/api/v1/investigations/{investigation_id}/run")
def run_investigation_endpoint(
    investigation_id: str,
) -> VendorSecurityAssessment | None:

    if not investigation_id.strip():
        raise HTTPException(
            status_code=400,
            detail="Investigation ID is required.",
        )

    logger.info("Investigation started: investigation_id=%s", investigation_id)

    try:
        result = run_investigation(investigation_id)

        if result["error"]:
            if result["error_type"] == "EricUnavailableError":
                status_code = 503
                detail = "The investigation service is temporarily unavailable."
            else:
                status_code = 502
                detail = "The investigation service returned an unsuccessful response."

            logger.error(
                "Eric capability discovery failed: investigation_id=%s error_type=%s",
                investigation_id,
                result["error_type"],
            )

            raise HTTPException(status_code=status_code, detail=detail)

        if result["blocked"]:
            raise HTTPException(
                status_code=403,
                detail="The investigation could not be completed because required evidence was not available.",
            )
    except EricUnavailableError as exc:
        logger.warning(
            "Investigation unavailable because Eric could not be reached: "
            "investigation_id=%s",
            investigation_id,
        )
        raise HTTPException(
            status_code=503,
            detail="The investigation service is temporarily unavailable.",
        ) from exc
    except EricTimeoutError as exc:
        logger.warning(
            "Investigation unavailable because Eric took too long to respond: "
            "investigation_id=%s",
            investigation_id,
        )
        raise HTTPException(
            status_code=504,
            detail="The investigation service took too long to respond.",
        ) from exc
    except EricAPIError as exc:
        logger.error(
            "Eric returned an unsuccessful HTTP response: investigation_id=%s",
            investigation_id,
        )
        raise HTTPException(
            status_code=502,
            detail="The investigation service returned an unsuccessful response.",
        ) from exc
    except EricInvalidResponseError as exc:
        logger.error(
            "Eric returned an invalid response: investigation_id=%s",
            investigation_id,
        )
        raise HTTPException(
            status_code=502,
            detail="The investigation service returned an invalid response.",
        ) from exc
    except ValueError as exc:
        logger.info(
            "Investigation not found: investigation_id=%s",
            investigation_id,
        )
        raise HTTPException(
            status_code=404,
            detail="Investigation not found.",
        ) from exc

    logger.info("Investigation completed: investigation_id=%s", investigation_id)

    return result["assessment"]


@router.post(
    "/api/v1/ai-use-case-assessments",
    response_model=AIUseCaseAssessment,
)
def assess_ai_use_case(
    submission: AIUseCaseSubmission,
    assessment_service: Annotated[
        AIUseCaseAssessmentService,
        Depends(get_ai_use_case_assessment_service),
    ],
) -> AIUseCaseAssessment:
    try:
        return assessment_service.assess(submission)
    except (APIError, OutputParserException) as exc:
        logger.exception("AI use-case assessment failed")
        raise HTTPException(
            status_code=503,
            detail="The assessment service is temporarily unavailable.",
        ) from exc


app.include_router(router)
app.include_router(live_demo.router)
