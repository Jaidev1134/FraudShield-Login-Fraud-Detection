import numpy as np
import pandas as pd
import joblib
from sklearn.ensemble import RandomForestClassifier, IsolationForest
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import classification_report
from generate_data import generate_synthetic_data

FEATURES = ['failed_attempts', 'hours_since_last_login', 'ip_changed',
            'login_hour', 'device_changed', 'country_changed']

def train():
    print("Generating synthetic data...")
    df = generate_synthetic_data(10000)
    
    X = df[FEATURES]
    y = df['is_fraud']
    
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
    
    scaler = StandardScaler()
    X_train_scaled = scaler.fit_transform(X_train)
    X_test_scaled = scaler.transform(X_test)
    
    print("Training Random Forest...")
    rf = RandomForestClassifier(n_estimators=100, random_state=42, class_weight='balanced')
    rf.fit(X_train_scaled, y_train)
    
    print("Training Isolation Forest (anomaly detection)...")
    iso = IsolationForest(contamination=0.1, random_state=42)
    iso.fit(X_train_scaled)
    
    y_pred = rf.predict(X_test_scaled)
    print("\nClassification Report:")
    print(classification_report(y_test, y_pred))
    
    model_bundle = {
        'rf': rf,
        'iso': iso,
        'scaler': scaler,
        'features': FEATURES
    }
    
    joblib.dump(model_bundle, 'model.pkl')
    print("\nModel saved to model.pkl")
    return model_bundle

if __name__ == '__main__':
    train()