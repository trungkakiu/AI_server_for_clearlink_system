# db/model/ActorModel.py
from sqlalchemy import Column, String, Enum, Boolean, DateTime, func
from app.database import Base

class ActorModel(Base):
    __tablename__ = "Actor_model"

    id = Column(String(255), primary_key=True)
    name = Column(String(255), nullable=False)
    email = Column(String(255), nullable=False)
    phone_number = Column(String(20), nullable=False, default="03xxxxxxx")
    address_1 = Column(String(255))
    public_key = Column(String(255), nullable=False)
    
    role = Column(Enum("admin", "shiper", "transporter", "staff", "user", "manufacturer", "distributor", "retailer"), default="user")
    status = Column(Enum("active", "block", "pairing", "ban", "pending"), default="pending")
    setup_status = Column(Enum("no_setup", "pending", "ban", "setup"), default="no_setup")
    
    is_prime = Column(Boolean, default=False)
    updatedAt = Column(DateTime, default=func.now(), onupdate=func.now())
    createdAt = Column(DateTime, default=func.now())