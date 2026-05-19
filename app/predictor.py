import joblib
import pandas as pd
import os
import logging

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(CURRENT_DIR)
MODEL_ROOT = os.path.join(PROJECT_ROOT, "model")

model_cache = {}

def load_bundle(company_id: str):
    """Tìm và nạp bộ model phù hợp cho từng công ty"""
    if company_id in model_cache:
        return model_cache[company_id]

    specific_path = os.path.join(MODEL_ROOT, company_id, "model_bundle.pkl")
    default_path = os.path.join(MODEL_ROOT, "default", "tracechain_model_v10.pkl")
    
    target_path = specific_path if os.path.exists(specific_path) else default_path

    try:
        if not os.path.exists(target_path):
            logging.error(f"Không tìm thấy bất kỳ model nào tại {target_path}")
            return None
            
        bundle = joblib.load(target_path)
        model_cache[company_id] = bundle
        return bundle
    except Exception as e:
        logging.error(f"Lỗi khi nạp model bundle: {str(e)}")
        return None

def preprocess(data: dict, bundle: dict):
    """Tiền xử lý dữ liệu: Tự động khớp theo khuôn mẫu của Model"""
    df = pd.DataFrame([data])
    
    encoders = bundle.get("encoders", bundle.get("label_encoders", {}))
    scaler = bundle["scaler"]
    expected_cols = bundle["features"] 
    for col in expected_cols:
        if col not in df.columns:
            df[col] = 0.0
    
    df = df[expected_cols]

    for col, le in encoders.items():
        if col in df.columns:
          
            df[col] = df[col].apply(lambda x: le.transform([str(x)])[0] if str(x) in le.classes_ else -1)

    if hasattr(scaler, "feature_names_in_"):
        numeric_cols = scaler.feature_names_in_
        df[numeric_cols] = df[numeric_cols].astype(float)
        df[numeric_cols] = scaler.transform(df[numeric_cols])
    
    return df
def predict(data: dict):
    """Hàm dự đoán chính được gọi từ main.py"""
    company_id = data.get("company_id", "default")
    
    bundle = load_bundle(company_id)
    if not bundle:
        return 0.5

    try:
        df_final = preprocess(data, bundle)
        df_final = df_final.astype(float) 
        model = bundle["model"]
        prob = model.predict_proba(df_final)[0][1]
        print_debug_info(df_final)
        return float(prob)
        
    except Exception as e:
        logging.error(f"Lỗi trong quá trình dự đoán: {str(e)}")
        return 0.5

def print_debug_info(df):
    """Hàm hỗ trợ soi dữ liệu trước khi vào AI"""
    print("\n"+ "="*50)
    print("[X-QUANG] DỮ LIỆU ĐANG CHUI VÀO AI:")
    for col in df.columns:
        print(f"- {col}: {df[col].iloc[0]}")
    print("="*50 + "\n")