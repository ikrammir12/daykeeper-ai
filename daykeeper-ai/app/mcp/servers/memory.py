"""MCP tools for Daykeeper's saved memories and notes."""

from __future__ import annotations

from mcp.server import MCPServer

from app.mcp.authorization import has_scope, require_owner, run_authorized
from app.mcp.serialization import document_dict, json_value, memory_dict, note_dict


def create_memory_server(owner_id: int) -> MCPServer:
    """Create a memory MCP server whose user identity cannot be supplied by a tool caller."""
    require_owner(owner_id)
    server = MCPServer(
        "daykeeper-memory",
        title="Daykeeper Memory",
        description="Read and write the current user's saved memories and notes.",
        instructions="Use only for memory and note operations. User identity is fixed by the trusted host.",
        version="0.1.0",
    )

    if has_scope("memory:write"):
        @server.tool()
        def save_memory(title: str, content: str, category: str = "") -> dict:
            """Save a durable fact or preference to the current user's personal memory."""
            def operation(db):
                from app.services.memory_service import MemoryService
                memory = MemoryService.save_memory(
                    db, owner_id, title, content, category or None
                )
                return {"memory": memory_dict(memory)}
            return run_authorized(owner_id, "memory:write", operation)

        @server.tool()
        def create_note(title: str, content: str) -> dict:
            """Create a note in the current user's Daykeeper notebook."""
            def operation(db):
                from app.services.note_service import NoteService
                return {"note": note_dict(NoteService.create_note(db, owner_id, title, content))}
            return run_authorized(owner_id, "memory:write", operation)

    if has_scope("memory:read"):
        @server.tool()
        def list_memories() -> dict:
            """List saved memories belonging to the current user."""
            def operation(db):
                from app.services.memory_service import MemoryService
                items = MemoryService.get_memories(db, owner_id)
                return {"memories": [memory_dict(item) for item in items]}
            return run_authorized(owner_id, "memory:read", operation)

        @server.tool()
        def list_notes() -> dict:
            """List notes belonging to the current user."""
            def operation(db):
                from app.services.note_service import NoteService
                items = NoteService.get_notes(db, owner_id)
                return {"notes": [note_dict(item) for item in items]}
            return run_authorized(owner_id, "memory:read", operation)

        @server.tool()
        def search_memory(
            query: str,
            top_k: int = 5,
            source_type: str = "",
        ) -> dict:
            """Find relevant saved documents, notes, and selected conversation content by meaning."""
            def operation(db):
                from app.services.knowledge_base_service import KnowledgeBaseService
                if not 1 <= top_k <= 10:
                    raise ValueError("top_k must be between 1 and 10.")
                selected_type = source_type.strip() or None
                if selected_type not in {None, "document", "note", "conversation"}:
                    raise ValueError("source_type must be document, note, conversation, or empty.")
                matches = KnowledgeBaseService.search(
                    owner_id=owner_id, query=query, top_k=top_k, source_type=selected_type
                )
                return {"matches": json_value(matches)}
            return run_authorized(owner_id, "memory:read", operation)

        @server.tool()
        def answer_from_memory(
            question: str,
            top_k: int = 5,
            source_type: str = "",
        ) -> dict:
            """Answer from the current user's indexed knowledge and return source references."""
            def operation(db):
                from app.services.knowledge_base_service import KnowledgeBaseService
                if not 1 <= top_k <= 10:
                    raise ValueError("top_k must be between 1 and 10.")
                selected_type = source_type.strip() or None
                if selected_type not in {None, "document", "note", "conversation"}:
                    raise ValueError("source_type must be document, note, conversation, or empty.")
                return json_value(KnowledgeBaseService.ask(
                    owner_id=owner_id, question=question, top_k=top_k, source_type=selected_type
                ))
            return run_authorized(owner_id, "memory:read", operation)

        @server.tool()
        def get_document(document_id: int) -> dict:
            """Get metadata for one uploaded document owned by the current user."""
            def operation(db):
                from app.services.document_service import DocumentService
                document = DocumentService.get_document(db, document_id, owner_id)
                return {"document": document_dict(document)}
            return run_authorized(owner_id, "memory:read", operation)

    return server

