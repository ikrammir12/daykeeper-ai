# Register all models with SQLAlchemy metadata
from app.models.user import User
from app.models.document import Document
from app.models.note import Note
from app.models.saved_memory import SavedMemory
from app.models.conversation_session import ConversationSession
from app.models.message import Message