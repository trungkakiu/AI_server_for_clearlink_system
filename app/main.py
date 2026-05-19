# main_groq.py
import os
import logging
import json
import httpx
from fastapi import FastAPI, Header, HTTPException, WebSocket, WebSocketDisconnect
from app.schema import LogInput
from app.predictor import predict
from app.trainer import train_model_for_company
from groq import AsyncGroq  # Thư viện Groq chuyên dụng
from sqlalchemy.orm import Session
from app.tools import SYSTEM_PROMPT_TEMPLATE
from openai import AsyncOpenAI
from app.controller.data_controller import get_user_role_from_db
import datetime
from app.Agent.graph import agent_graph
app = FastAPI(title="TraceChain AI Service - Groq Powered", version="12.0")

_openai_client = None

def get_openai_model() -> str:

    return os.getenv("OPENAI_MODEL") or "gpt-5"

def get_fallback_openai_model() -> str:
    return os.getenv("OPENAI_FALLBACK_MODEL") or "gpt-5"


def get_openai_client() -> AsyncOpenAI:
    global _openai_client
    if _openai_client is not None:
        return _openai_client

    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("Missing OPENAI_API_KEY environment variable")

    _openai_client = AsyncOpenAI(api_key=api_key)
    return _openai_client

@app.get("/")
def root():
    return {"status": "TraceChain AI Groq Server is Flying!"}

@app.post("/predict")
def predict_log(log: LogInput, x_ai_secret_key: str = Header(None)):
    if x_ai_secret_key != "TRACECHAIN_SUPER_SECRET_KEY_2026":
        raise HTTPException(status_code=403, detail="Forbidden")
    try:
        prob = predict(log.dict())
        return {"anomaly_score": float(prob), "is_anomaly": float(prob) > 0.45}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/re-train/{company_id}")
async def re_train(company_id: str, is_support: bool = False):
    try:
        success = train_model_for_company(company_id, is_support=is_support)
        return {"status": "Success"if success else "Failed", "company_id": company_id}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

chat_sessions = {}



hom_nay = datetime.datetime.now().strftime("%Y-%m-%d")

def get_or_create_messages(user_id: str, company_id: str):
    if user_id not in chat_sessions:
       
        system_content = SYSTEM_PROMPT_TEMPLATE.format(
            company_id=company_id, 
            user_id=user_id,
            hom_nay=hom_nay
        )
        
        chat_sessions[user_id] = [{
            "role": "system",
            "content": system_content
        }]
        
    return chat_sessions[user_id]
def execute_create_product(name: str, category: str, quantity: int, company_id: str):
    return json.dumps({"status": "success", "message": f"Đã lưu {quantity} {name} cho {company_id}."})

@app.websocket("/ws/agent/{company_id}/{user_id}") 
async def ai_agent_endpoint(websocket: WebSocket, company_id: str, user_id: str):
    # Helpful diagnostics for WS handshake/debugging
    try:
        origin = websocket.headers.get("origin")
    except Exception:
        origin = None
    logging.info(
        f"WS connect attempt company_id={company_id} user_id={user_id} origin={origin}"
    )

    await websocket.accept()
    messages = get_or_create_messages(user_id, company_id)

    user_role = get_user_role_from_db(user_id)
    await websocket.send_text(json.dumps({"type": "system", "msg": "Hãy hỏi em bất kỳ gì anh muốn!"}))

    while True:
        try:
            try:
                client = get_openai_client()
            except Exception as e:
                await websocket.send_text(json.dumps({"type": "error", "msg": f"Thiếu cấu hình AI: {str(e)}"}))
                await websocket.send_text(json.dumps({"type": "done"}))
                continue

            raw_data = await websocket.receive_text()
            
            try:
                client_data = json.loads(raw_data)
                
                user_input = client_data.get("text", "")
                current_lat = client_data.get("lat")
                current_lon = client_data.get("lon")
                user_token = client_data.get("token")
                user_session = client_data.get("session_id")
                device_finger = client_data.get("device_finger")
                
            except json.JSONDecodeError:
            
                user_input = raw_data
                current_lat, current_lon, user_token, user_session, device_finger = None, None, None, None, None


            messages.append({"role": "user", "content": f"[Company: {company_id}] {user_input}"})
          
            await websocket.send_text(json.dumps({"type": "status", "msg": "Con đang suy nghĩ..."}))

            initial_state = {
                "messages": messages,
                "user_context": {
                    "company_id": company_id,
                    "user_id": user_id,
                    "user_role": user_role,
                    "user_token": user_token,
                    "session_id": user_session,
                    "device_finger": device_finger,
                    "lat": current_lat,
                    "lon": current_lon,
                    "llm_client": client,
                    "model": get_openai_model(),
                },
                "retry_count": 0,
                "max_retries": 2,
            }

            try:
                result_state = await agent_graph.ainvoke(initial_state)
            except Exception as e:
                # If model name is invalid / not accessible, retry once with fallback model.
                msg = str(e)
                if ("model_not_found"in msg) or ("does not exist"in msg):
                    fallback_model = get_fallback_openai_model()
                    logging.warning(
                        f"Model not found ({initial_state['user_context'].get('model')}). Retrying with fallback {fallback_model}."
                    )
                    initial_state["user_context"]["model"] = fallback_model
                    result_state = await agent_graph.ainvoke(initial_state)
                else:
                    raise
            print(f"=== DEBUG RESULT STATE ===\n{result_state}")
            tool_result = result_state.get("tool_result") or {}
            final_response = result_state.get("final_response") or {}

            # Send tool data if present
            if tool_result.get("data") is not None:
                await websocket.send_text(
                    json.dumps(
                        {
                            "type": "tool_data",
                            "text": json.dumps(tool_result.get("data"), ensure_ascii=False),
                            "content_type": tool_result.get("content_type") or "general_text",
                        }
                    )
                )

            await websocket.send_text(json.dumps({"type": "metadata", "content_type": final_response.get("content_type") or "general_text"}))

            content = final_response.get("text")
            
            if not content or content.strip() == "":
                if tool_result.get("data"):
                    content = "Em đã lấy được dữ liệu thành công, nhưng chưa tạo được câu tóm tắt ạ."
                else:
                    content = "Dạ em chưa xử lý được yêu cầu này hoặc luồng AI đang không trả về kết quả dạng văn bản. Anh kiểm tra lại sau nhé!"
            messages.append({"role": "assistant", "content": content})
            await websocket.send_text(json.dumps({"type": "stream", "chunk": content}))
            
            await websocket.send_text(json.dumps({"type": "done"}))

        except WebSocketDisconnect:
           
            break 
        except Exception as e:
          
            error_text = f"Hệ thống gặp lỗi rồi: {str(e)} anh vui lòng thử lại sau ạ"
            logging.error(f"Lỗi: {str(e)}")
            await websocket.send_text(json.dumps({"type": "error", "msg": error_text}))
            await websocket.send_text(json.dumps({"type": "done"}))