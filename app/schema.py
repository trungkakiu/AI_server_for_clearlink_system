# schema.py
from pydantic import BaseModel
from typing import Optional

class LogInput(BaseModel):
    company_id: str
    actor_role: str
    action_type: str
    payload_diff_score: float
    latitude: float
    longitude: float
    is_within_geofence: int
    blockchain_status: str
    response_time_ms: int
    time_since_last_action: int
    process_step: int
    hour_of_day: int
    device_hash: Optional[int] = 0
    ip_hash: Optional[int] = 0

    # --- Dữ liệu Session (Node.js gửi sang) ---
    session_action_count: float = 1.0
    session_duration: float = 0.0
    session_unique_actions: float = 1.0
    session_avg_diff: float = 0.0

    # --- Dữ liệu Baseline (Node.js gửi sang HOẶC Python tự query) ---
    actor_avg_time: float = 0.0
    actor_std_time: float = 0.0
    actor_total_actions: float = 1.0