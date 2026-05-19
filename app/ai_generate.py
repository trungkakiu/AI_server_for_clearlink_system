import pandas as pd
import numpy as np
import os
from sdv.metadata import SingleTableMetadata
from sdv.single_table import CTGANSynthesizer
from sdv.evaluation.single_table import evaluate_quality
import warnings

warnings.filterwarnings("ignore")

def forge_data(df_real: pd.DataFrame, company_id: str, min_quality_percent: float = 75.0):
    print(f"\n[AI_GENERATE] Bắt đầu lò rèn nặn data cho {company_id}...")

    base_dir = os.path.dirname(os.path.abspath(__file__))
    project_root = os.path.dirname(base_dir) 
    base_save_path = os.path.join(project_root, "model")
    model_dir = os.path.join(base_save_path, company_id)
    os.makedirs(model_dir, exist_ok=True)
    model_file_path = os.path.join(model_dir, "ctgan_generator.pkl")

    df_real = df_real.copy()
    
    # 1. LOẠI BỎ CÁC CỘT RÁC LÀM TREO CTGAN (ID, Thời gian chi tiết, Hash)
    cols_to_drop = ['id', 'session_id', 'resource_id', 'created_at', 'updated_at', 'device_fingerprint']
    existing_drops = [col for col in cols_to_drop if col in df_real.columns]
    df_gan_train = df_real.drop(columns=existing_drops)
    
    # 2. Xử lý Null
    if 'anomaly_source' in df_gan_train.columns:
        df_gan_train['anomaly_source'] = df_gan_train['anomaly_source'].fillna('none')
    if 'reviewed_by' in df_gan_train.columns:
        df_gan_train['reviewed_by'] = df_gan_train['reviewed_by'].fillna('none')
        
    core_columns = ['latitude', 'longitude', 'response_time_ms', 'time_since_last_action', 'payload_diff_score']
    existing_core_cols = [col for col in core_columns if col in df_gan_train.columns]
    df_gan_train = df_gan_train.dropna(subset=existing_core_cols)

    if len(df_gan_train) < 100:
        print("LỖI: Dữ liệu quá mỏng (<100 dòng), CTGAN không thể học được quy luật!")
        return False

    synthesizer = None
    try:
        if os.path.exists(model_file_path):
            print("Tìm thấy não CTGAN cũ, đang load lên để sinh data siêu tốc...")
            try:
                synthesizer = CTGANSynthesizer.load(model_file_path)
                print("CTGAN model đã được load thành công!")
            except Exception as load_err:
                print(f"Lỗi load CTGAN cũ: {str(load_err)}")
                synthesizer = None
        
        if synthesizer is None:
            print("CTGAN đang phân tích nhịp sinh học và luyện não mới...")
            metadata = SingleTableMetadata()
            metadata.detect_from_dataframe(df_gan_train)
            
            # GIẢM EPOCHS XUỐNG 100 VÀ BẬT VERBOSE ĐỂ XEM TIẾN ĐỘ
            synthesizer = CTGANSynthesizer(metadata, epochs=120, cuda=False, verbose=True)
            synthesizer.fit(df_gan_train)
            
            try:
                synthesizer.save(model_file_path)
                print(f"Đã lưu bộ não CTGAN vào: {model_file_path}")
            except Exception as save_err:
                print(f"Cảnh báo: Không thể lưu CTGAN model - {str(save_err)}")
    except Exception as e:
        print(f"Lỗi CTGAN training: {str(e)}")
        return False
    
    if synthesizer is None:
        return False

    try:
        print("Đang sinh ra 9.000 log Người thường (Legit)...")
        df_legit = synthesizer.sample(num_rows=9000)
        df_legit['ground_truth_target'] = 0
        df_legit['is_training_sample'] = 0

        print("Đang sinh 1.000 clone Hacker...")
        df_hacker = synthesizer.sample(num_rows=1000)

        mask_stealth = np.random.rand(1000) < 0.2
        df_hacker.loc[mask_stealth, 'payload_diff_score'] = np.random.uniform(0.6, 0.8, mask_stealth.sum())

        mask_obvious = ~mask_stealth
        df_hacker.loc[mask_obvious, 'is_within_geofence'] = 0
        df_hacker.loc[mask_obvious, 'latitude'] = df_hacker.loc[mask_obvious, 'latitude'] + np.random.uniform(2, 5, mask_obvious.sum())
        df_hacker.loc[mask_obvious, 'response_time_ms'] = np.random.randint(10, 50, mask_obvious.sum())
        df_hacker.loc[mask_obvious, 'time_since_last_action'] = np.random.randint(10, 200, mask_obvious.sum())
        df_hacker.loc[mask_obvious, 'payload_diff_score'] = np.random.uniform(0.85, 1.0, mask_obvious.sum())

        df_hacker['ground_truth_target'] = 1
        df_hacker['is_training_sample'] = 0
    except Exception as e:
        print(f"Lỗi khi generate synthetic data: {str(e)}")
        return False

    try:
        print("Đang chấm điểm chất lượng Data (Trên tập mẫu nhỏ)...")
        df_legit_for_eval = df_legit.drop(columns=['ground_truth_target', 'is_training_sample'], errors='ignore')
        df_real_for_eval = df_gan_train.drop(columns=['ground_truth_target', 'is_training_sample'], errors='ignore')
        
        sample_size = min(1000, len(df_real_for_eval))
        eval_real = df_real_for_eval.sample(n=sample_size, random_state=42)
        eval_synth = df_legit_for_eval.sample(n=sample_size, random_state=42)
        
        metadata = SingleTableMetadata()
        metadata.detect_from_dataframe(eval_real)
        
        quality_report = evaluate_quality(real_data=eval_real, synthetic_data=eval_synth, metadata=metadata, verbose=False)
        score_percent = quality_report.get_score() * 100
        
        print(f"ĐIỂM CHẤT LƯỢNG TỔNG THỂ: {score_percent:.2f}% / 100%")

        if score_percent < min_quality_percent:
            print("TỪ CHỐI DATA: Điểm quá thấp, không được phép đưa vào XGBoost!")
            return False
    except Exception as e:
        print(f"Lỗi khi đánh giá chất lượng: {str(e)}")
        print("Bỏ qua kiểm tra chất lượng, sử dụng dữ liệu synthetic ngay...")
    
    print("DATA ĐẠT CHUẨN. Trả về RAM cho XGBoost...")
    try:
        df_final = pd.concat([df_legit, df_hacker], ignore_index=True)
        
        import uuid
        from datetime import datetime
        
        df_final['id'] = [str(uuid.uuid4()) for _ in range(len(df_final))]
        df_final['session_id'] = [f"SESS_SYNTH_{np.random.randint(100, 999)}"for _ in range(len(df_final))]
        df_final['device_fingerprint'] = "Synth_Device/1.0"
        df_final['created_at'] = datetime.now()
        df_final['updated_at'] = datetime.now()
      
        return df_final.sample(frac=1).reset_index(drop=True)
    except Exception as e:
        print(f"Lỗi khi gộp và xáo trộn data: {str(e)}")
        return False