
# Import filesystem and path utilities
from pathlib import Path

# Generate unique filenames
from uuid import uuid4

# Validate DOCX archive structure
import zipfile

# Import FastAPI upload and error handling
from fastapi import UploadFile, HTTPException

# Import SQLAlchemy session
from sqlalchemy.orm import Session

# Import Document model
from app.models.document import Document

# Import Document repository
from app.repositories.document_repository import DocumentRepository


# Set project root directory
PROJECT_ROOT = Path(__file__).resolve().parents[2]

# Define directory where uploaded files will be stored
UPLOAD_DIR = PROJECT_ROOT / "storage" / "documents"

# Set maximum upload size to 10 MB
MAX_FILE_SIZE = 10 * 1024 * 1024

# Set file reading chunk size to 1 MB
CHUNK_SIZE = 1024 * 1024

# Define supported file extensions and their MIME types
ALLOWED_TYPES = {
    ".pdf": "application/pdf",
    ".txt": "text/plain",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
}


# Define DocumentService class
def _count_pdf_pages(path) -> int | None:
    try:
        from pypdf import PdfReader

        return len(PdfReader(path).pages)
    except Exception:
        return None


class DocumentService:

    
    # Retrieve all documents belonging to a user
    @staticmethod
    def get_documents(
        db: Session,
        owner_id: int
    ) -> list[Document]:

        # Ask repository to retrieve user's documents
        documents = DocumentRepository.get_all_by_owner(
            db,
            owner_id
        )

        # Return the document list
        return documents

    # Retrieve one document belonging to a user
    @staticmethod
    def get_document(
        db: Session,
        document_id: int,
        owner_id: int
    ) -> Document:

        # Ask repository to find document and verify ownership
        document = DocumentRepository.get_by_id(
            db,
            document_id,
            owner_id
        )

        # Return 404 if document does not exist or belongs to another user
        if document is None:
            raise HTTPException(
                status_code=404,
                detail="Document not found"
            )

        # Return the requested document
        return document
    # Upload and save a document
    @staticmethod
    async def upload(
        db: Session,
        owner_id: int,
        file: UploadFile
    ) -> Document:

        # Get original filename safely
        original_filename = (file.filename or "document").replace("\\", "/").split("/")[-1]

        # Extract file extension
        extension = Path(original_filename).suffix.lower()

        # Reject unsupported file extensions
        if extension not in ALLOWED_TYPES:
            raise HTTPException(
                status_code=400,
                detail="Unsupported file type"
            )

        # Get expected MIME type
        expected_content_type = ALLOWED_TYPES[extension]

        # Read the MIME type provided by the client
        provided_content_type = (file.content_type or "").split(";")[0].lower()

        # Reject unexpected MIME types
        if provided_content_type not in (
            expected_content_type,
            "application/octet-stream"
        ):
            raise HTTPException(
                status_code=400,
                detail="File content type does not match its extension"
            )

        # Read the first bytes to validate basic file signatures
        header = await file.read(8)

        # Reject empty files
        if not header:
            raise HTTPException(
                status_code=400,
                detail="Empty files are not allowed"
            )

        # Validate PDF file signature
        if extension == ".pdf" and not header.startswith(b"%PDF-"):
            raise HTTPException(
                status_code=400,
                detail="Invalid PDF file"
            )

        # Validate DOCX ZIP signature
        if extension == ".docx" and not header.startswith(b"PK"):
            raise HTTPException(
                status_code=400,
                detail="Invalid DOCX file"
            )

        # Create a separate directory for this user's documents
        user_directory = UPLOAD_DIR / str(owner_id)
        user_directory.mkdir(parents=True, exist_ok=True)

        # Generate a unique filename to avoid collisions
        unique_filename = f"{uuid4().hex}{extension}"

        # Build the destination path
        destination = user_directory / unique_filename

        # Initialize uploaded file size
        file_size = len(header)

        try:

            # Open destination file in binary write mode
            with destination.open("wb") as output_file:

                # Save the initial file bytes
                output_file.write(header)

                # Read and save the remaining file in chunks
                while chunk := await file.read(CHUNK_SIZE):

                    # Increase the total file size
                    file_size += len(chunk)

                    # Reject files exceeding 10 MB
                    if file_size > MAX_FILE_SIZE:
                        raise HTTPException(
                            status_code=413,
                            detail="File exceeds the 10 MB limit"
                        )

                    # Write the current chunk to disk
                    output_file.write(chunk)

            # Verify that DOCX is a valid archive with Word content
            if extension == ".docx":
                with zipfile.ZipFile(destination) as archive:
                    names = set(archive.namelist())

                    if not {
                        "[Content_Types].xml",
                        "word/document.xml"
                    }.issubset(names):
                        raise HTTPException(
                            status_code=400,
                            detail="Invalid Word document"
                        )

        except Exception:

            # Remove partial or invalid files
            destination.unlink(missing_ok=True)

            # Return the original error
            raise

        # Convert storage path to a relative project path
        relative_path = destination.relative_to(PROJECT_ROOT).as_posix()

        # Create document metadata object
        document = Document(
            owner_id=owner_id,
            original_filename=original_filename[:100],
            storage_path=relative_path,
            content_type=expected_content_type,
            size_bytes=file_size,
            page_count=_count_pdf_pages(destination) if extension == ".pdf" else None,
        )

        try:

            # Save metadata through the repository
            saved_document = DocumentRepository.create(db, document)

            # Return saved document metadata
            return saved_document

        except Exception:

            # Roll back failed database transaction
            db.rollback()

            # Remove the uploaded file if database saving fails
            destination.unlink(missing_ok=True)

            # Return the original error
            raise
    # Update a document's editable metadata
    @staticmethod
    def update_document(
        db: Session,
        document_id: int,
        owner_id: int,
        updates: dict
    ) -> Document:

        # Only allow the original filename to be changed
        allowed_fields = {"original_filename"}

        # Reject unsupported fields
        if not updates or not set(updates).issubset(allowed_fields):
            raise HTTPException(
                status_code=400,
                detail="Only original_filename can be updated"
            )

        # Get the new filename
        filename = updates.get("original_filename")

        # Validate filename
        if not isinstance(filename, str):
            raise HTTPException(
                status_code=400,
                detail="Filename must be a string"
            )

        # Remove unnecessary spaces
        filename = filename.strip()

        # Reject empty or excessively long filenames
        if not filename or len(filename) > 100:
            raise HTTPException(
                status_code=400,
                detail="Filename must contain 1 to 100 characters"
            )

        # Update document through repository
        document = DocumentRepository.update(
            db=db,
            document_id=document_id,
            owner_id=owner_id,
            updates={"original_filename": filename}
        )

        # Return 404 if document does not exist or ownership fails
        if document is None:
            raise HTTPException(
                status_code=404,
                detail="Document not found"
            )

        # Return updated document
        return document
    # Delete a document and its physical file
    @staticmethod
    def delete_document(
        db: Session,
        document_id: int,
        owner_id: int
    ) -> bool:

        # Find document and verify ownership
        document = DocumentRepository.get_by_id(
            db,
            document_id,
            owner_id
        )

        # Stop if document does not exist
        if document is None:
            raise HTTPException(
                status_code=404,
                detail="Document not found"
            )

        # Resolve the physical file path
        file_path = (PROJECT_ROOT / document.storage_path).resolve()

        # Ensure the file is inside the document storage directory
        try:
            file_path.relative_to(UPLOAD_DIR.resolve())
        except ValueError:
            raise HTTPException(
                status_code=500,
                detail="Invalid document storage path"
            )

        # Delete the database record
        deleted = DocumentRepository.delete(
            db=db,
            document_id=document_id,
            owner_id=owner_id
        )

        # Check whether deletion succeeded
        if not deleted:
            raise HTTPException(
                status_code=404,
                detail="Document not found"
            )

        # Delete the physical file if it exists
        file_path.unlink(missing_ok=True)

        return True