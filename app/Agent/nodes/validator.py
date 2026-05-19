from typing import Any, Dict

from app.Agent.state import AgentState


def _is_retryable_error(err: Dict[str, Any] | None) -> bool:
    if not err:
        return False
    t = (err.get("type") or "").lower()
    # network/transport/parse-style errors: retry makes sense
    return t in {"timeout", "network", "http", "parse", "tool_string", "error"}


async def validator_node(state: AgentState) -> AgentState:
    tool_result = state.get("tool_result") or {}
    ok = bool(tool_result.get("ok"))
    err = tool_result.get("error")

    if ok:
        state["validation"] = {"ok": True, "retryable": False, "errors": []}
        # Provide a safe default natural-language response (LLM-free)
        ct = tool_result.get("content_type") or "general_text"
        tool_name = tool_result.get("tool_name")
        tool_args = tool_result.get("tool_args") or {}

        if tool_name == "update_my_profile":
            if tool_args.get("phone_number"):
                state["final_response"] = {
                    "text": f"Dạ xong rồi ạ! Em đã cập nhật số điện thoại của Anh thành {tool_args.get('phone_number')}.",
                    "content_type": "general_text",
                }
            elif tool_args.get("name"):
                state["final_response"] = {
                    "text": f"Dạ xong rồi ạ! Em đã cập nhật tên của Anh thành {tool_args.get('name')}.",
                    "content_type": "general_text",
                }
            elif tool_args.get("address_1"):
                state["final_response"] = {
                    "text": "Dạ xong rồi ạ! Em đã cập nhật địa chỉ mới cho Anh.",
                    "content_type": "general_text",
                }
            else:
                state["final_response"] = {
                    "text": "Dạ xong rồi ạ! Em đã cập nhật thông tin tài khoản cho Anh thành công.",
                    "content_type": "general_text",
                }
            return state

        if ct in {"profile_card", "shipping_card", "shipping_list"}:
            state["final_response"] = {"text": "Dạ Anh ơi, thông tin Anh cần đây ạ.", "content_type": "general_text"}
        else:
            state["final_response"] = {"text": "Dạ xong rồi ạ!", "content_type": "general_text"}
        return state

    retryable = _is_retryable_error(err)
    errors = []
    if err:
        errors.append(
            {
                "type": err.get("type") or "unknown",
                "message": err.get("message") or "Tool failed",
                "hint": "Hãy thử gọi lại tool với args đơn giản hơn, hoặc sửa args bị thiếu/sai kiểu.",
            }
        )
    else:
        errors.append({"type": "unknown", "message": "Tool failed", "hint": "Thử gọi lại tool."})

    state["validation"] = {"ok": False, "retryable": retryable, "errors": errors}
    return state
