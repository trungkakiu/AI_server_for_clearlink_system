import joblib
model = None

def load_model():
    global model
    if model is None:
        model = joblib.load("model/tracechain_model_v10.pkl")
    return model