import uuid
from sqlalchemy import Column, String, Integer, Float, Boolean, Numeric, Enum, ForeignKey, DateTime
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from app.database import Base # Khai báo Base tùy theo cấu trúc FastAPI của Bác

class ActivityLogTraceChain(Base):
    __tablename__ = "Activity_Log_TraceChain"
    __table_args__ = {
        'comment': 'Bảng lưu trữ lịch sử hoạt động tổng thể phục vụ huấn luyện mô hình Anomaly Detection'
    }

    # Dùng String(36) kết hợp uuid4 để đồng bộ với kiểu UUIDV4 của Node.js
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()), comment="Mã định danh duy nhất cho mỗi bản ghi log")

    # --- NHÓM ĐỊNH DANH (WHO) ---
    # Bác nhớ trỏ đúng tên bảng actor_model trong DB ở ForeignKey nhé
    actor_id = Column(String, ForeignKey("actor_model.id"), nullable=False, comment="ID của người thực hiện hành động")
    session_id = Column(String, nullable=True, comment="ID phiên làm việc: Giúp AI nhóm các hành động rời rạc")
    company_id = Column(String, nullable=False, comment="ID của công ty/tổ chức sở hữu actor")

    actor_role = Column(
        Enum("manufacturer", "distributor", "admin", "retailer", "transporter", "user", name="actor_role_enum"), 
        nullable=False, 
        comment="Vai trò của actor tại thời điểm log"
    )

    action_type = Column(
        Enum("CRUD_CREATE", "CRUD_UPDATE", "CRUD_DELETE", "SOCKET_EMIT", "BC_PUSH", name="action_type_enum"), 
        nullable=False, 
        comment="Loại tác động hệ thống"
    )
    
    resource_id = Column(String, nullable=True, comment="ID của đối tượng bị tác động (Ví dụ: Order_001, Milestone_XYZ)")
    payload_diff_score = Column(Float, default=0.0, comment="Điểm số chênh lệch dữ liệu (đã qua tiền xử lý)")

    # --- NHÓM VỊ TRÍ & THIẾT BỊ (WHERE & CONTEXT) ---
    latitude = Column(Numeric(10, 8), nullable=True, comment="Tọa độ vĩ độ thực tế khi phát sinh hành động")
    longitude = Column(Numeric(11, 8), nullable=True, comment="Tọa độ kinh độ thực tế khi phát sinh hành động")
    is_within_geofence = Column(Boolean, default=True, comment="Xác nhận tọa độ có nằm trong vùng an toàn")
    device_fingerprint = Column(String, nullable=True, comment="Mã định danh thiết bị")
    ip_address = Column(String(45), nullable=True, comment="Địa chỉ IP thực hiện request")
    hour_of_day = Column(Integer, nullable=True, comment="Khung giờ thực hiện hành động (0-23)")

    ground_truth_target = Column(Integer, default=0, comment="0: Người thường, 1: Hacker (Chỉ dùng cho training)")

    # --- NHÓM QUY TRÌNH & BLOCKCHAIN (CHAIN CONTEXT) ---
    process_step = Column(Integer, nullable=True, comment="Thứ tự bước trong quy trình vận chuyển (Ví dụ: Bước 2/5)")
    blockchain_status = Column(
        Enum("not_pushed", "pending", "confirmed", "failed", name="blockchain_status_enum"), 
        default="not_pushed", 
        comment="Trạng thái On-chain"
    )

    # --- NHÓM HIỆU NĂNG ---
    response_time_ms = Column(Integer, nullable=True, comment="Thời gian xử lý của hệ thống (ms)")
    time_since_last_action = Column(Integer, nullable=True, comment="Khoảng thời gian (ms) từ action trước đó của cùng actor")
    
    is_verified_label = Column(
        Enum("pending", "true_anomaly", "false_positive", name="is_verified_label_enum"), 
        default="pending", 
        comment="Xác nhận của admin về anomaly"
    )
    reviewed_by = Column(String, nullable=True)
    anomaly_source = Column(Enum("rule", "ai", name="anomaly_source_enum"), nullable=True)

    is_training_sample = Column(Boolean, default=False, comment="Đánh dấu bản ghi này đã được dùng để train AI hay chưa")

    # --- TIMESTAMPS (Tương đương với timestamps: true & underscored: true) ---
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    # --- ASSOCIATIONS ---
    # Tương đương với Activity_Log_TraceChain.belongsTo(models.Actor_model)
    performer = relationship("ActorModel", backref="activity_logs")