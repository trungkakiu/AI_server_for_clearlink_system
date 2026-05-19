from sqlalchemy import Column, String, Integer, JSON, DECIMAL, DateTime, Enum, Boolean, func
from sqlalchemy.ext.declarative import declarative_base

from app.database import Base

class ShippingOrder(Base):
    __tablename__ = "shipping_order"

    id = Column(String(255), primary_key=True)
    sender_id = Column(String(255), nullable=False)
    customer_id = Column(String(255), nullable=False)
    shipping_partner = Column(String(255))
    
    # Các mốc thời gian
    Date_of_request_for_loading = Column(DateTime)
    Date_of_request_for_delivery = Column(DateTime)
    Loading_date = Column(DateTime)
    Date_of_delivery = Column(DateTime)

    # Dữ liệu tài chính
    total_ship_price = Column(DECIMAL(10, 2))
    product_total_price = Column(DECIMAL(13, 3))
    amount_ship_received = Column(DECIMAL(10, 2))
    debt = Column(DECIMAL(10, 2))

    # Dữ liệu Logistics (JSON)
    fleet_assignments = Column(JSON, default=[])
    fleet_current_locations = Column(JSON, default={})
    fleet_status = Column(JSON, default={})
    
    # Trạng thái Enums
    status = Column(String(50), default="draft")
    payment_status = Column(String(50), default="unpaid")
    onchain_status = Column(String(50), default="agreement_pending")
    blockchain_tx = Column(String(255))

    # Thông tin vị trí
    start_add = Column(String(255))
    target_add = Column(String(255))
    Delivery_completed = Column(Boolean, default=False)