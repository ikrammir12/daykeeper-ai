
# Import FastAPI tools
from fastapi import APIRouter, UploadFile, File, Depends

# Import SQLAlchemy Session
from sqlalchemy.orm import Session

# Import database dependency
from app.db.session import get_db

# Import document service
from app.services.document_service import DocumentService


# Create document API router
router = APIRouter(
    prefix="/api/documents",
    tags=["Documents"]
)


# Endpoint for uploading documents
@router.post("/upload")
async def upload_document(
    owner_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):

    # Send file to document service
    document = await DocumentService.upload(
        db=db,
        owner_id=owner_id,
        file=file
    )

    # Return document information
    return {
        "message": "Document uploaded successfully",
        "id": document.id,
        "filename": document.original_filename,
        "size_bytes": document.size_bytes,
        "content_type": document.content_type
    }


# Endpoint for retrieving all documents of a user
@router.get("")
def get_all_documents(
    owner_id: int,
    db: Session = Depends(get_db)
):

    # Retrieve documents through document service
    documents = DocumentService.get_documents(
        db=db,
        owner_id=owner_id
    )

    # Return document information
    return {
        "owner_id": owner_id,
        "total_documents": len(documents),
        "documents": [
            {
                "id": document.id,
                "filename": document.original_filename,
                "size_bytes": document.size_bytes,
                "content_type": document.content_type
            }
            for document in documents
        ]
    }


# Endpoint for retrieving one document
@router.get("/{document_id}")
def get_single_document(
    document_id: int,
    owner_id: int,
    db: Session = Depends(get_db)
):

    # Retrieve document through document service
    document = DocumentService.get_document(
        db=db,
        document_id=document_id,
        owner_id=owner_id
    )

    # Return document information
    return {
        "id": document.id,
        "owner_id": document.owner_id,
        "filename": document.original_filename,
        "size_bytes": document.size_bytes,
        "content_type": document.content_type
    }


# Endpoint for updating document metadata
@router.patch("/{document_id}")
def update_document(
    document_id: int,
    owner_id: int,
    updates: dict,
    db: Session = Depends(get_db)
):

    # Update document through document service
    document = DocumentService.update_document(
        db=db,
        document_id=document_id,
        owner_id=owner_id,
        updates=updates
    )

    # Return updated document information
    return {
        "message": "Document updated successfully",
        "id": document.id,
        "filename": document.original_filename
    }


# Endpoint for deleting a document
@router.delete("/{document_id}")
def delete_document(
    document_id: int,
    owner_id: int,
    db: Session = Depends(get_db)
):

    # Delete document through document service
    DocumentService.delete_document(
        db=db,
        document_id=document_id,
        owner_id=owner_id
    )

    # Return deletion confirmation
    return {
        "message": "Document deleted successfully",
        "document_id": document_id
    }