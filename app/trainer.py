import pandas as pd
import numpy as np
import os
import joblib
import xgboost as xgb
import hashlib

from sklearn.preprocessing import LabelEncoder, MinMaxScaler
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report, roc_auc_score
from sqlalchemy import create_engine, text
from .ai_generate import forge_data

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(BASE_DIR)
MODEL_ROOT = os.path.join(PROJECT_ROOT, "model")
DEFAULT_MODEL_PATH = os.path.join(MODEL_ROOT, "default", "tracechain_model_v10.pkl")

DB_URL = "mysql+pymysql://root:123456@localhost:3399/supply_chain_metadatabase"
engine = create_engine(DB_URL)

def stable_hash(value: str, mod: int = 1000):
    if value is None:
        return 0
    return int(hashlib.md5(str(value).encode()).hexdigest(), 16) % mod

def train_model_for_company(company_id: str, is_support: bool = False):
    print(f"\n[TRAIN] Bắt đầu quy trình luyện não cho: {company_id} | Chế độ Support: {is_support}")

    try:
        query = f"""
            SELECT * FROM Activity_Log_TraceChain
            WHERE company_id = '{company_id}'
            AND is_training_sample = 0
            ORDER BY created_at ASC
            LIMIT 10000
        """
        df = pd.read_sql(query, engine)

        if len(df) < 500:
            print(f"Từ chối train. Chỉ có {len(df)} logs mới (Yêu cầu >= 500).")
            return False

        trained_ids = df['id'].tolist()
        df['ground_truth_target'] = 0 
        
        if 'is_verified_label' in df.columns:
            df.loc[df['is_verified_label'] == 'true_anomaly', 'ground_truth_target'] = 1
            df.loc[df['is_verified_label'] == 'false_positive', 'ground_truth_target'] = 0

    except Exception as e:
        print(f"Lỗi khi kéo dữ liệu và xử lý nhãn: {str(e)}")
        return False

    path = os.path.join(MODEL_ROOT, company_id)
    bundle_path = os.path.join(path, "model_bundle.pkl")
    has_specific_model = os.path.exists(bundle_path)

    df_train = df.copy()
    
    if not has_specific_model or (has_specific_model and is_support):
        print(f"⚙️ Kích hoạt CTGAN - Cần augment data (Model: {has_specific_model}, is_support: {is_support})")
        
        try:
            df_synthetic = forge_data(df_train, company_id)
            
            if df_synthetic is not False:
                df_train = pd.concat([df_train, df_synthetic], ignore_index=True)
                print(f"Đã hòa trộn thành công! Tổng kích thước data mang đi Train: {len(df_train)} dòng.")
            else:
                print("CTGAN rèn data thất bại. XGBoost sẽ chỉ học trên Data thật!")
        except Exception as e:
            print(f"Lỗi CTGAN: {str(e)}")
            print("Fallback: Tiếp tục training với dữ liệu thật từ DB mà không augment.")
    else:
        print("Bỏ qua CTGAN. Tiến hành Fine-Tune thuần túy trên Data thật từ DB.")

    df = df_train.copy()

    try:
        if "ground_truth_target"not in df.columns or df['ground_truth_target'].isnull().all():
            print("Lỗi: Không có nhãn ground_truth_target hợp lệ. Hủy quá trình.")
            return False
    except Exception as e:
        print(f"Lỗi xử lý ground_truth: {str(e)}")
        return False

    try:
        session_group = df.groupby("session_id")
        df["session_action_count"] = session_group["action_type"].transform("count")
        df["session_duration"] = session_group["time_since_last_action"].transform("sum")
        df["session_unique_actions"] = session_group["action_type"].transform("nunique")
        df["session_avg_diff"] = session_group["payload_diff_score"].transform("mean")

        actor_stats = df.groupby("actor_id").agg({
            "time_since_last_action": ["mean", "std"],
            "action_type": "count"
        }).reset_index()
        actor_stats.columns = ["actor_id", "actor_avg_time", "actor_std_time", "actor_total_actions"]
        df = df.merge(actor_stats, on="actor_id", how="left")

        df["device_hash"] = df["device_fingerprint"].apply(stable_hash)
        df["ip_hash"] = df["ip_address"].apply(stable_hash)

        categorical_cols = ["actor_role", "action_type", "blockchain_status"]
        numeric_cols = [
            "payload_diff_score", "latitude", "longitude", "response_time_ms",
            "time_since_last_action", "process_step", "hour_of_day", "is_within_geofence",
            "session_action_count", "session_duration", "session_unique_actions",
            "session_avg_diff", "actor_avg_time", "actor_std_time", "actor_total_actions"
        ]
        feature_cols = categorical_cols + numeric_cols + ["device_hash", "ip_hash"]


        df[feature_cols] = df[feature_cols].fillna(0)
    except Exception as e:
        print(f"Lỗi feature engineering: {str(e)}")
        return False

   
    try:
        path = os.path.join(MODEL_ROOT, company_id)
        bundle_path = os.path.join(path, "model_bundle.pkl")
        os.makedirs(path, exist_ok=True)

        old_bundle = None
        if os.path.exists(bundle_path):
            print("Tìm thấy não riêng, tải hệ quy chiếu cũ...")
            old_bundle = joblib.load(bundle_path)
        elif os.path.exists(DEFAULT_MODEL_PATH):
            print("🧬 Tìm thấy V10, tải hệ quy chiếu từ Base Model...")
            old_bundle = joblib.load(DEFAULT_MODEL_PATH)
    except Exception as e:
        print(f"Lỗi khi load model bundle: {str(e)}")
        print("Sẽ khởi tạo model mới từ con số 0")
        old_bundle = None

    try:
        if old_bundle:
            encoders = old_bundle["encoders"]
            scaler = old_bundle["scaler"]
            
            for col in categorical_cols:
                le = encoders.get(col, LabelEncoder())
                known_classes = set(le.classes_) if hasattr(le, 'classes_') else set()
                new_classes = set(df[col].astype(str).unique())
                all_classes = list(known_classes | new_classes)
                
                le.fit(all_classes)
                df[col] = le.transform(df[col].astype(str))
                encoders[col] = le
                
            df[numeric_cols] = scaler.partial_fit(df[numeric_cols]).transform(df[numeric_cols])
        else:
           
            encoders = {}
            for col in categorical_cols:
                le = LabelEncoder()
                df[col] = le.fit_transform(df[col].astype(str))
                encoders[col] = le

            scaler = MinMaxScaler()
            df[numeric_cols] = scaler.fit_transform(df[numeric_cols])
    except Exception as e:
        print(f"Lỗi encoding/scaling: {str(e)}")
        return False

    try:
        X = df[feature_cols]
        y = df["ground_truth_target"].astype(int)

        
        if len(y.unique()) > 1:
            X_train, X_test, y_train, y_test = train_test_split(
                X, y, test_size=0.2, random_state=42, stratify=y
            )
            pos_weight = (len(y_train) - sum(y_train)) / (sum(y_train) + 1)
        else:
            print("Data hiện tại chỉ có 1 nhãn (Toàn người thường hoặc Toàn Hacker). Chuyển sang chế độ học không chia test.")
            X_train, y_train = X, y
            X_test, y_test = None, None
            pos_weight = 1
    except Exception as e:
        print(f"Lỗi data split: {str(e)}")
        return False

    try:
        if old_bundle:
            print("Đang tiến hành truyền nội công (Fine-tuning)...")
            model = old_bundle["model"]
            model.set_params(scale_pos_weight=pos_weight)
            
            model.fit(X_train, y_train, xgb_model=model.get_booster())
        else:
            print("🌱 Đang khởi tạo não mới từ con số 0...")
            model = xgb.XGBClassifier(
                n_estimators=200, max_depth=5, learning_rate=0.05,
                subsample=0.8, colsample_bytree=0.8, eval_metric="logloss", 
                scale_pos_weight=pos_weight, random_state=42
            )
            model.fit(X_train, y_train)
    except Exception as e:
        print(f"Lỗi khi training model: {str(e)}")
        return False

    try:
        if X_test is not None:
            y_pred = model.predict(X_test)
            y_prob = model.predict_proba(X_test)[:, 1]
            print(classification_report(y_test, y_pred))
            print("AUC:", roc_auc_score(y_test, y_prob))
        else:
            print("Bỏ qua Report vì không đủ nhãn để chia tập Test.")
    except Exception as e:
        print(f"Lỗi khi đánh giá model: {str(e)}")

    try:
        bundle = {
            "model": model,
            "scaler": scaler,
            "encoders": encoders,
            "features": feature_cols
        }
        joblib.dump(bundle, bundle_path)
        print(f"Đã đóng gói model thành công tại: {bundle_path}")
    except Exception as e:
        print(f"Lỗi khi lưu model: {str(e)}")
        return False
    try:
        if trained_ids:
            with engine.begin() as conn:
                bind_names = [f"id_{i}"for i in range(len(trained_ids))]
                bind_string = ", ".join([f":{name}"for name in bind_names])
                
                update_query = f"UPDATE Activity_Log_TraceChain SET is_training_sample = 1 WHERE id IN ({bind_string})"
                params = {name: trained_ids[i] for i, name in enumerate(bind_names)}
                
                conn.execute(text(update_query), params)
            print(f"🔒 Đã khóa {len(trained_ids)} bản ghi log thành công.")
    except Exception as e:
        print(f"Lỗi khi khóa dữ liệu: {str(e)}")

    return True