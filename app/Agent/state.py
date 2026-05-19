from typing import Any, Dict, List, Optional, TypedDict


class ValidationState(TypedDict, total=False):
    ok: bool
    retryable: bool
    errors: List[Dict[str, Any]]


class ToolRequest(TypedDict, total=False):
    name: str
    args: Dict[str, Any]


class ToolResult(TypedDict, total=False):
    ok: bool
    data: Any
    error: Optional[Dict[str, Any]]
    content_type: str


class AgentState(TypedDict, total=False):
    messages: List[Dict[str, Any]]
    user_context: Dict[str, Any]
    tool_request: Optional[ToolRequest]
    tool_result: Optional[ToolResult]
    validation: Optional[ValidationState]
    retry_count: int
    max_retries: int
    final_response: Optional[Dict[str, Any]]  # {text, content_type, tool_data?}
from typing import Any, Dict, List, Optional, TypedDict

class ValidationState(TypedDict, total=False):
    ok: bool
    retryable: bool
    errors: List[Dict[str, Any]]

class ToolRequest(TypedDict, total=False):
    name: str
    args: Dict[str, Any]

class ToolResult(TypedDict, total=False):
    ok: bool
    data: Any
    error: Optional[Dict[str, Any]]
    content_type: str

class AgentState(TypedDict, total=False):
    messages: List[Dict[str, Any]]
    user_context: Dict[str, Any]
    tool_request: Optional[ToolRequest]
    tool_result: Optional[ToolResult]
    validation: Optional[ValidationState]
    retry_count: int
    max_retries: int
    final_response: Optional[Dict[str, Any]]  # {text, content_type, tool_data?}