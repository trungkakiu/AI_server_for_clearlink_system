from sqlalchemy.orm import Session
from db.model.ShippingOrder_model import ShippingOrder
from db.model.ActorModel_model import ActorModel
from app.database import SessionLocal
from sqlalchemy import desc, asc, and_
import json
import logging
from datetime import datetime
from db.model.resultform import resultform
import httpx

async def query_shipments_from_db(endpoint_url: str, user_token: str, form_data: dict, lat: float = None, lng: float = None, resource_id: str = None, user_session: str = None, device_finger: str = None):

    auth_header = f"Bearer {user_token}".strip() if user_token else ""
    
    headers = {
        "Authorization": auth_header,
        "Content-Type": "application/json",
        "x-tracechain-lat": str(lat) if lat else "",
        "x-tracechain-lon": str(lng) if lng else "",
        "x-resource-id": str(resource_id) if resource_id else "",
        "x-session-id": user_session,
        "User-Agent": device_finger if device_finger else "AI-Agent-Crawler"
    }   

    payload = form_data 

    async with httpx.AsyncClient() as client:
        try:
            # NodeJS route is defined as GET. Controller currently reads req.body,
            # so we send JSON body via request("GET", ...).
            response = await client.request("GET", endpoint_url, headers=headers, json=payload, timeout=5.0)
            
            try:
                res_data = response.json()
            except Exception:
                return resultform(
                    ok=False,
                    data=None,
                    error={"type": "parse", "message": f"NodeJS trả về không phải JSON (HTTP {response.status_code})."},
                    content_type="error",
                )

            # Standardized error schema (after your change): RC/RM
            if "RC"in res_data and res_data.get("RC") in (-401, -403, -429, -500, 401, 403, 429, 500):
                rc = res_data.get("RC")
                err_type = "auth"if rc in (-401, -403, 401, 403) else ("rate_limit"if rc in (-429, 429) else "error")
                return resultform(ok=False, data=None, error={"type": err_type, "message": res_data.get("RM", "Lỗi xác thực")}, content_type="error")

            if res_data.get("RC") == 200:
                shipment_list = res_data.get("RD", [])
                
                if not shipment_list:
                    return resultform(ok=False, data=None, error={"type": "empty", "message": "Dạ Anh ơi, hệ thống báo trống, em không thấy đơn nào khớp yêu cầu ạ."}, content_type="shipping_list")

                if len(shipment_list) == 1:
                    s = shipment_list[0]
                    card_data = {
                        "Mã đơn hàng": s.get("ID"),
                        "Trạng thái": s.get("Status"),
                        "Điểm đến": s.get("Đến"),
                        "Ngày tạo": s.get("Ngày"),
                        "Số lượng": s.get("Số lượng"),
                        "Trọng lượng": s.get("Trọng lượng"),
                        "Blockchain": s.get("Blockchain")
                    }
                    return resultform(ok=True, data=card_data, error=None, content_type="shipping_card")
                
                return resultform(ok=True, data=shipment_list, error=None, content_type="shipping_list")
            
            else:
                return resultform(ok=False, data=None, error={"type": "error", "message": f"Dạ Anh ơi, hệ thống báo lỗi: {res_data.get('RM', 'Lỗi không xác định')}"}, content_type="error")
                
        except Exception as e:
            return resultform(ok=False, data=None, error={"type": "error", "message": f"Dạ em không kết nối được với Server TraceChain: {str(e)}"}, content_type="error")
    

def get_my_profile_from_db(user_id: str):
    
    session = SessionLocal()
    try:
        user = session.query(ActorModel).filter(ActorModel.id == user_id).first()
        if not user:
            return resultform(ok=False, data=None, error={"type": "empty", "message": "Dạ anh ơi, em không tìm thấy thông tin tài khoản của anh trên hệ thống ạ."}, content_type="profile_card")

        data = {
            "Tên": user.name,
            "Email": user.email,
            "Số điện thoại": user.phone_number,
            "Vai trò": user.role,
            "Trạng thái": user.status,
            "Ví Blockchain (Public Key)": user.public_key,
            "Địa chỉ": user.address_1
        }
        return resultform(ok=True, data=data, error=None, content_type="profile_card")
    except Exception as e:
        print(f"[DEBUG] Lỗi Profile: {str(e)}")
        return resultform(ok=False, data=None, error={"type": "error", "message": f"Lỗi truy vấn thông tin: {str(e)}"}, content_type="error")
    finally:
        session.close()


def get_user_role_from_db(user_id: str):
    session = SessionLocal()
    try:
        user = session.query(ActorModel).filter(ActorModel.id == user_id).first()
        return user.role if user else "user"
    except Exception as e:
        print(f"Lỗi lấy Role: {str(e)}")
        return "user"
    finally:
        session.close()

async def update_user_profile_in_db(endpoint_url: str, user_token: str, form_data: dict, lat: float = None, lng: float = None, resource_id: str = None, user_session: str = None, device_finger: str = None):

    auth_header = f"Bearer {user_token}".strip() if user_token else ""

    headers = {
        "Authorization": auth_header,
        "Content-Type": "application/json",
        "x-tracechain-lat": str(lat) if lat else "",
        "x-tracechain-lon": str(lng) if lng else "",
        "x-resource-id": str(resource_id) if resource_id else "",
        "x-session-id": user_session,
        "User-Agent": device_finger if device_finger else "AI-Agent-Crawler"
    }
    

    payload = {
        "formData": form_data
    }
  
    async with httpx.AsyncClient() as client:
        try:
           
            response = await client.put(endpoint_url, headers=headers, json=payload, timeout=5.0)
            

            raw_text = response.text

            try:
                res_data = response.json()
              
            except Exception as json_err:
                return resultform(ok=False, data=None, error={"type": "error", "message": f"Dạ anh, hệ thống Node.js đang bị lỗi sập trang (HTTP {response.status_code}). Anh thông báo cho quản trị viên để xem nguyên nhân nhé!"}, content_type="error")

            # Standardized error schema (after your change): RC/RM
            if "RC"in res_data and res_data.get("RC") in (-401, -403, -429, -500, 401, 403, 429, 500):
                rc = res_data.get("RC")
                err_type = "auth"if rc in (-401, -403, 401, 403) else ("rate_limit"if rc in (-429, 429) else "error")
                return resultform(ok=False, data=None, error={"type": err_type, "message": res_data.get("RM", "Lỗi xác thực")}, content_type="error")

            if res_data.get("RC") == 200:
                user_data = res_data.get("RD", {})
                card_data = {
                    "Tên": user_data.get("name", ""),
                    "Email": user_data.get("email", ""),
                    "Số điện thoại": user_data.get("phone_number", ""),
                    "Vai trò": user_data.get("role", ""),
                    "Trạng thái": user_data.get("status", "active"),
                    "Ví Blockchain (Public Key)": user_data.get("public_key", ""),
                    "Địa chỉ": user_data.get("address_1", "")
                }
              
                return resultform(ok=True, data=card_data, error=None, content_type="profile_card")
            
            else:
              
                return resultform(ok=False, data=None, error={"type": "error", "message": f"Dạ anh ơi, hệ thống báo lỗi ạ: {res_data.get('RM', 'Lỗi không xác định')}"}, content_type="error")      
                
        except httpx.RequestError as req_err:
            print(f"LỖI KẾT NỐI MẠNG: {req_err}")
            return resultform(ok=False, data=None, error={"type": "error", "message": f"Dạ em không kết nối được với Server chính: {str(req_err)}"}, content_type="error")
        except Exception as e:
            print(f"LỖI KHÔNG XÁC ĐỊNH: {e}")
            return resultform(ok=False, data=None, error={"type": "error", "message": f"Dạ em gặp lỗi khi xử lý: {str(e)}"}, content_type="error")