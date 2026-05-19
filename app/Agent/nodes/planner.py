import json
import re
from typing import Any, Dict, Optional

from openai import AsyncOpenAI



from app.Agent.state import AgentState
from app.tools import SYSTEM_PROMPT_TEMPLATE

import datetime


_PLANNER_SYSTEM = (
    "Bạn là Planner của agent. Nhiệm vụ: chọn 1 trong 2 hành động:\n"
    "1) call_tool: gọi đúng tool và args hợp lệ.\n"
    "2) respond: trả lời trực tiếp nếu không cần tool.\n\n"
    "Luôn trả về JSON đúng schema, KHÔNG kèm văn bản ngoài JSON.\n\n"
    "Tool catalog (đúng tên + args):\n"
    "- get_my_profile: {} (xem hồ sơ của Anh)\n"
    "- update_my_profile: {\"name\"?: string, \"phone_number\"?: string, \"address_1\"?: string}\n"
    "- query_shipments: {\"shipment_ids\"?: string[], \"status\"?: string, \"start_date\"?: string, \"end_date\"?: string, \"limit\"?: number, \"sort_order\"?: \"asc\"|\"desc\"}\n"
    "- create_product: {\"name\": string, \"category\": string, \"quantity\": number}\n\n"
    "Quy tắc hiểu ý (tiếng Việt):\n"
    "- Nếu Anh muốn đổi/cập nhật/sửa số điện thoại và có số mới (VD: \"thay đổi số điện thoại ... thành 0987...\") -> call_tool update_my_profile với phone_number.\n"
    "- Nếu Anh nói \"thay đổi số điện thoại\"nhưng CHƯA đưa số mới -> respond hỏi 1 câu xin số điện thoại mới.\n"
    "- Nếu Anh muốn đổi tên/địa chỉ -> update_my_profile tương ứng.\n"
    "- Nếu Anh muốn xem hồ sơ -> get_my_profile.\n\n"
    "Ví dụ 1 (đổi SĐT):\n"
    "{\"action\":\"call_tool\",\"tool_name\":\"update_my_profile\",\"tool_args\":{\"phone_number\":\"0987654321\"},\"response_text\":\"\"}\n"
    "Ví dụ 2 (thiếu SĐT):\n"
    "{\"action\":\"respond\",\"tool_name\":null,\"tool_args\":{},\"response_text\":\"Dạ Anh cho em xin số điện thoại mới anh muốn đổi sang là bao nhiêu ạ?\"}\n\n"
    "Schema:\n"
    "{\n"
    '  "action": "call_tool"| "respond",\n'
    '  "tool_name": "create_product"|"query_shipments"|"get_my_profile"|"update_my_profile"|null,\n'
    '  "tool_args": { ... },\n'
    '  "response_text": "..."\n'
    "}\n"
)


def _safe_json_loads(text: str) -> Dict[str, Any]:
    try:
        return json.loads(text)
    except Exception:
        m = re.search(r"\{[\s\S]*\}", text)
        if not m:
            return {}
        try:
            return json.loads(m.group(0))
        except Exception:
            return {}


async def planner_node(state: AgentState) -> AgentState:
    hom_nay = datetime.datetime.now().strftime("%Y-%m-%d")
    user_context = state.get("user_context") or {}
    company_id = user_context.get("company_id")
    user_id = user_context.get("user_id")


    messages = state.get("messages") or []

    has_system = bool(messages) and (messages[0].get("role") == "system")
    system_prompt = ""if has_system else SYSTEM_PROMPT_TEMPLATE.format(company_id=company_id, user_id=user_id, hom_nay=hom_nay)
    validation = state.get("validation") or {}
    error_feedback = ""
    if validation and not validation.get("ok") and validation.get("errors"):
        error_feedback = f"\n\nLần trước tool lỗi: {json.dumps(validation.get('errors'), ensure_ascii=False)}"

    planner_messages = [{"role": "system", "content": _PLANNER_SYSTEM + ("\n\n"+ system_prompt if system_prompt else "") + error_feedback}]
    planner_messages.extend(messages)

    client: Optional[AsyncOpenAI] = user_context.get("llm_client")
    if client is None:
        api_key = user_context.get("openai_api_key")
        client = AsyncOpenAI(api_key=api_key) if api_key else AsyncOpenAI()

    model = user_context.get("model") or "gpt-5"
    resp = await client.chat.completions.create(
        model=model,
        messages=planner_messages,
        max_completion_tokens=400,
        temperature=0.2,
        response_format={"type": "json_object"},
    )
    content = (resp.choices[0].message.content or "").strip()
    plan = _safe_json_loads(content)

    action = plan.get("action")
    if action == "respond":
        state["tool_request"] = None
        state["final_response"] = {"text": plan.get("response_text") or "", "content_type": "general_text"}
        return state

    if action == "call_tool":
        state["final_response"] = None
        state["tool_request"] = {
            "name": plan.get("tool_name"),
            "args": plan.get("tool_args") or {},
        }
        return state

    state["tool_request"] = None
    state["final_response"] = {
        "text": "Dạ Anh ơi, em chưa hiểu rõ yêu cầu. Anh nói lại giúp em theo cách khác được không ạ?",
        "content_type": "general_text",
    }
    return state
