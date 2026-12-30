"""Host endpoints for MCP tool discovery and approved tool invocation."""

from fastapi import APIRouter, HTTPException

from app.mcp.client_manager import MCPClientManager, MCPHostError
from app.mcp.schemas import MCPToolCallRequest

router = APIRouter(prefix="/api/mcp", tags=["MCP Integration"])
manager = MCPClientManager()


@router.get("/tools")
def discover_mcp_tools(
    owner_id: int,
    workflow: str,
):
    """Discover only tools enabled for this owner and workflow."""
    try:
        tools = manager.discover_tools_sync(owner_id, workflow)
        return {"workflow": workflow, "tools": tools, "total": len(tools)}
    except PermissionError as error:
        raise HTTPException(status_code=403, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except Exception as error:
        raise HTTPException(status_code=502, detail="MCP tool discovery failed.") from error


@router.post("/tools/call")
def call_mcp_tool(owner_id: int, request: MCPToolCallRequest):
    """Call a tool only when it is approved for the requested workflow and scopes."""
    try:
        result = manager.call_tool_sync(
            owner_id=owner_id,
            workflow=request.workflow,
            tool_name=request.tool_name,
            arguments=request.arguments,
        )
        if result.get("ok") is False:
            error = result.get("error") or {}
            code = error.get("code")
            status_code = {
                "unauthorized": 403,
                "invalid_argument": 422,
                "service_error": error.get("status_code", 400),
                "tool_failed": 502,
            }.get(code, 502)
            raise HTTPException(status_code=status_code, detail=error.get("message", "MCP tool failed."))
        return result
    except HTTPException:
        raise
    except PermissionError as error:
        raise HTTPException(status_code=403, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except MCPHostError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error
    except Exception as error:
        raise HTTPException(status_code=502, detail="The MCP tool call failed.") from error
