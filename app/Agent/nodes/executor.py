import json
from typing import Any, Dict, Optional

from app.Agent.state import AgentState
from app.tools import ENDPOINT_URL, ROOT, ROLE_PERMISSIONS
from app.controller.data_controller import (
    get_my_profile_from_db,
    query_shipments_from_db,
    update_user_profile_in_db,
)


async def executor_node(state: AgentState) -> AgentState:
    tool_request = state.get("tool_request") or {}
    tool_name = tool_request.get("name")
    tool_args: Dict[str, Any] = tool_request.get("args") or {}

    user_context = state.get("user_context") or {}
    user_role = user_context.get("user_role") or "user"
    allowed_tools = ROLE_PERMISSIONS.get(user_role, ["get_my_profile", "update_my_profile"])

    # Default tool_result (in case planner asked for nothing/invalid)
    tool_result: Dict[str, Any] = {
        "ok": False,
        "data": None,
        "error": {"type": "invalid_tool", "message": "Tool không hợp lệ."},
        "content_type": "error",
    }

    if not tool_name:
        state["tool_result"] = tool_result
        return state

    if tool_name not in allowed_tools:
        state["tool_result"] = {
            "ok": False,
            "data": None,
            "error": {"type": "permission", "message": "Không đủ thẩm quyền để dùng tool này."},
            "content_type": "error",
        }
        return state

    # Dispatch tools
    if tool_name == "get_my_profile":
        tool_result = get_my_profile_from_db(user_context.get("user_id"))

    elif tool_name == "update_my_profile":
        url = ENDPOINT_URL["update_my_profile"].format(root=ROOT, User_id=user_context.get("user_id"))
        tool_result = await update_user_profile_in_db(
            endpoint_url=url,
            user_token=user_context.get("user_token"),
            form_data=tool_args,
            lat=user_context.get("lat"),
            lng=user_context.get("lon"),
            resource_id=user_context.get("user_id"),
            user_session=user_context.get("session_id"),
            device_finger=user_context.get("device_finger"),
        )
    
    elif tool_name == "query_shipments":
        url = ENDPOINT_URL["query_shipments"].format(root=ROOT)
        tool_result = await query_shipments_from_db(
            endpoint_url=url,
            user_token=user_context.get("user_token"),
            form_data=tool_args,
            lat=user_context.get("lat"),
            lng=user_context.get("lon"),
            resource_id=user_context.get("user_id"),
            user_session=user_context.get("session_id"),
            device_finger=user_context.get("device_finger"),
        )

    elif tool_name == "create_product":
        # Local demo tool (same semantics as current code)
        name = tool_args.get("name")
        category = tool_args.get("category")
        quantity = tool_args.get("quantity")
        company_id = user_context.get("company_id")
        tool_result = {
            "ok": True,
            "data": {"status": "success", "message": f"Đã lưu {quantity} {name} cho {company_id}.", "category": category},
            "error": None,
            "content_type": "general_text",
        }

    else:
        tool_result = {
            "ok": False,
            "data": None,
            "error": {"type": "unknown_tool", "message": "Tool này chưa được hỗ trợ."},
            "content_type": "error",
        }

    # Ensure tool_result is a dict (some older implementations may return string)
    if isinstance(tool_result, str):
        tool_result = {
            "ok": False,
            "data": None,
            "error": {"type": "tool_string", "message": tool_result},
            "content_type": "error",
        }

    # Carry tool metadata forward so validator can craft better user-facing text
    try:
        tool_result["tool_name"] = tool_name
        tool_result["tool_args"] = tool_args
    except Exception:
        pass

    state["tool_result"] = tool_result
    return state
