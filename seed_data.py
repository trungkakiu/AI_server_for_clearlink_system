import pandas as pd
import numpy as np
from sqlalchemy import text
from datetime import datetime, timedelta
import random
import uuid

try:
    from app.database import engine
except ImportError:
    print("Lỗi: Hãy đảm bảo Bác đang đứng ở thư mục gốc Project và chạy bằng lệnh: python seed_data.py")
    exit()

def generate_mock_data(start_date_str, end_date_str, n_rows=4999, company_id="MANUFACTURER_0697736"):
    print(f"🏗️  Bắt đầu nhào nặn {n_rows} dòng dữ liệu cho {company_id}...")
    print(f"📅 Khoảng thời gian: Từ {start_date_str} đến {end_date_str}")
    print(f"📍 Tọa độ chuẩn: Thái Nguyên (21.5833, 105.8078) | Khung giờ legit: 15h00 - 23h59")
    
    # 1. Xử lý khoảng thời gian
    start_date = datetime.strptime(start_date_str, "%Y-%m-%d")
    end_date = datetime.strptime(end_date_str, "%Y-%m-%d")
    time_delta = end_date - start_date
    
    if time_delta.total_seconds() <= 0:
        raise ValueError("Lỗi: Ngày kết thúc phải lớn hơn ngày bắt đầu!")

    # 2. SINH THỜI GIAN THEO CA LÀM VIỆC (15h - 23h)
    timestamps = []
    for _ in range(n_rows):
        random_day = start_date + timedelta(days=random.randint(0, time_delta.days))
        # Ép thời gian hoạt động chính vào dải từ 15:00:00 đến 23:59:59
        random_hour = random.randint(15, 23)
        random_minute = random.randint(0, 59)
        random_second = random.randint(0, 59)
        ts = random_day.replace(hour=random_hour, minute=random_minute, second=random_second)
        timestamps.append(ts)
        
    timestamps.sort() # Sắp xếp để tính time_since_last_action chuẩn xác

    device_fingerprints = [
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/147.0.0.0 Safari/537.36",
        "Mozilla/5.0 (iPhone; CPU iPhone OS 14_6 like Mac OS X)",
        "Mozilla/5.0 (Linux; Android 11; SM-G991B)",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)",
    ]
    
    actor_roles = ["manufacturer", "distributor", "admin", "retailer", "transporter"]
    actors = ["USER_208739837", "PRODUCTION_547623650", "PRODUCTION_904729061"]
    admins = ["USER_746145172"]

    last_action_tracker = {}
    data = []

    # TỌA ĐỘ GỐC TẠI THÁI NGUYÊN (Baseline)
    BASE_LAT = 21.58332691
    BASE_LNG = 105.80781140

    for ts in timestamps:
        actor_id = random.choice(actors)
        is_anomaly = True if random.random() < 0.1 else False 

        if actor_id in last_action_tracker:
            time_diff = ts - last_action_tracker[actor_id]
            tsla_ms = int(time_diff.total_seconds() * 1000)
        else:
            tsla_ms = random.randint(10000, 300000)
        
        last_action_tracker[actor_id] = ts
        
        # Base Row (Các trường mặc định)
        row = {
            "id": str(uuid.uuid4()),
            "company_id": company_id,
            "actor_id": actor_id,
            "actor_role": random.choice(actor_roles),
            "action_type": random.choice(["CRUD_CREATE", "CRUD_UPDATE", "CRUD_DELETE", "CRUD_GET"]),
            "session_id": f"SESS_{random.randint(100, 500)}",
            "resource_id": f"PROD_{random.randint(1000, 9999)}",
            "blockchain_status": random.choice(["not_pushed", "pending", "confirmed"]), 
            "device_fingerprint": random.choice(device_fingerprints),  
            "created_at": ts,
            "updated_at": ts, 
            "hour_of_day": ts.hour,
            "process_step": random.randint(1, 5),
            "is_training_sample": False,
        }

        # 3. Nâng cấp logic chia Case (Legit vs Anomaly)
        if not is_anomaly:
            # ---> DỮ LIỆU SẠCH (LEGIT) - Hoạt động tại xưởng Thái Nguyên <---
            row.update({
                "payload_diff_score": random.uniform(0.0, 0.3), 
                "is_within_geofence": 1, 
                # Lệch siêu nhỏ (cỡ chục mét trong phạm vi nhà máy)
                "latitude": BASE_LAT + random.uniform(-0.0005, 0.0005), 
                "longitude": BASE_LNG + random.uniform(-0.0005, 0.0005),
                "ip_address": f"192.168.1.{random.randint(1, 100)}", 
                "time_since_last_action": max(2000, tsla_ms), 
                "response_time_ms": random.randint(20, 150), 
                "ground_truth_target": 0,
                "is_verified_label": "pending",
                "anomaly_source": None,
                "reviewed_by": None
            })
        else:
            # ---> DỮ LIỆU BẤT THƯỜNG (ANOMALY) - Chọn 1 trong 4 kịch bản <---
            anomaly_type = random.choice(["TAMPERING", "GEOFENCE_BREACH", "BOT_SPAM", "OFF_HOURS", "WRONG_SHIFT"])
            
            if anomaly_type == "TAMPERING":
                # Sửa đổi dữ liệu payload cực lớn nhưng vẫn ngồi ở công ty
                row.update({
                    "payload_diff_score": random.uniform(0.7, 1.0),
                    "is_within_geofence": 1,
                    "latitude": BASE_LAT + random.uniform(-0.0005, 0.0005),
                    "longitude": BASE_LNG + random.uniform(-0.0005, 0.0005),
                    "ip_address": f"192.168.1.{random.randint(1, 100)}",
                    "time_since_last_action": tsla_ms,
                    "response_time_ms": random.randint(200, 800), 
                    "ground_truth_target": 1,
                    "anomaly_source": "rule"if random.random() < 0.5 else "ai",
                })
            
            elif anomaly_type == "GEOFENCE_BREACH":
                # Bị lộ tài khoản, ai đó đăng nhập từ Hà Nội hoặc xa hơn
                row.update({
                    "payload_diff_score": random.uniform(0.1, 0.5),
                    "is_within_geofence": 0,
                    # Trừ đi khoảng 0.5 độ (tương đương dạt về mạn Hà Nội)
                    "latitude": BASE_LAT - random.uniform(0.3, 0.8), 
                    "longitude": BASE_LNG + random.uniform(-0.1, 0.1),
                    "ip_address": f"45.112.{random.randint(1, 255)}.{random.randint(1, 255)}", 
                    "time_since_last_action": tsla_ms,
                    "response_time_ms": random.randint(100, 300),
                    "ground_truth_target": 1,
                    "anomaly_source": "rule",
                })

            elif anomaly_type == "BOT_SPAM":
                # Tool tự động bắn request liên tục (tốc độ không tưởng)
                row.update({
                    "payload_diff_score": 0.0,
                    "is_within_geofence": 1,
                    "latitude": BASE_LAT,
                    "longitude": BASE_LNG,
                    "ip_address": "192.168.1.99",
                    "time_since_last_action": random.randint(10, 100), # Rất ngắn (dưới 0.1s)
                    "response_time_ms": random.randint(10, 50),
                    "device_fingerprint": "python-requests/2.26.0", 
                    "ground_truth_target": 1,
                    "anomaly_source": "ai",
                })
            
            elif anomaly_type == "OFF_HOURS":
                # Nửa đêm lọ mọ dậy sửa dữ liệu (1h - 4h sáng)
                night_ts = ts.replace(hour=random.randint(1, 4))
                row.update({
                    "created_at": night_ts,
                    "updated_at": night_ts,
                    "hour_of_day": night_ts.hour,
                    "payload_diff_score": random.uniform(0.4, 0.8),
                    "is_within_geofence": 0, # Làm việc từ xa ở nhà, lệch vài km so với xưởng
                    "latitude": BASE_LAT + random.uniform(-0.05, 0.05),
                    "longitude": BASE_LNG + random.uniform(-0.05, 0.05),
                    "ip_address": f"113.190.{random.randint(1, 255)}.{random.randint(1, 255)}",
                    "time_since_last_action": random.randint(500000, 2000000), 
                    "response_time_ms": random.randint(50, 200),
                    "ground_truth_target": 1,
                    "anomaly_source": "ai",
                })

            elif anomaly_type == "WRONG_SHIFT":
                # Làm việc vào buổi sáng (8h - 11h), trái ca làm việc quy định (15h-23h)
                morning_ts = ts.replace(hour=random.randint(8, 11))
                row.update({
                    "created_at": morning_ts,
                    "updated_at": morning_ts,
                    "hour_of_day": morning_ts.hour,
                    "payload_diff_score": random.uniform(0.1, 0.4),
                    "is_within_geofence": 1,
                    "latitude": BASE_LAT + random.uniform(-0.0005, 0.0005),
                    "longitude": BASE_LNG + random.uniform(-0.0005, 0.0005),
                    "time_since_last_action": random.randint(500000, 2000000),
                    "ground_truth_target": 1,
                    "anomaly_source": "ai",
                })

            row["is_verified_label"] = random.choice(["true_anomaly", "false_positive", "pending"])
            row["reviewed_by"] = random.choice(admins) if row["is_verified_label"] != "pending"else None

        data.append(row)

    return pd.DataFrame(data)

# --- THIẾT LẬP ĐẦU VÀO TẠI ĐÂY ---
TARGET_COMPANY = "MANUFACTURER_0697736"
START_DATE = "2026-03-01" 
END_DATE = "2026-04-28"   
NUM_LOGS = 1978           

try:
    df_mock = generate_mock_data(START_DATE, END_DATE, NUM_LOGS, company_id=TARGET_COMPANY)
    
    # Bơm vào Database
    df_mock.to_sql(
        'Activity_Log_TraceChain', 
        con=engine, 
        if_exists='append', 
        index=False,
        chunksize=1000
    )
    print(f"Đã bơm thành công {NUM_LOGS} logs vào bảng Activity_Log_TraceChain.")

    # Cập nhật Counter
    with engine.begin() as conn:
        conn.execute(
            text("UPDATE Manufacturers SET log_counter = :count WHERE id = :cid"),
            {"count": NUM_LOGS, "cid": TARGET_COMPANY}
        )
    
    print(f"Đã set log_counter cho {TARGET_COMPANY} lên {NUM_LOGS}.")
    print("\n"+ "="*60)
    print("TẤT CẢ ĐÃ SẴN SÀNG!")
    print(f"Dữ liệu được rải đều từ {START_DATE} đến {END_DATE}.")
    print(f"Bây giờ Bác hãy dùng Postman bắn 1 request thật với company_id: {TARGET_COMPANY}")
    print("Node.js sẽ thấy counter chạm mốc và tự động gọi Python để LUYỆN NÃO!")
    print("="*60)

except Exception as e:
    print(f"Thất bại! Lỗi: {str(e)}")