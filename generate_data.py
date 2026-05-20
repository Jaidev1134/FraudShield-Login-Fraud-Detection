import numpy as np
import pandas as pd

def generate_synthetic_data(n_samples=5000):
    np.random.seed(42)
    
    data = {
        'failed_attempts': np.random.randint(0, 10, n_samples),
        'hours_since_last_login': np.random.exponential(24, n_samples),
        'ip_changed': np.random.binomial(1, 0.2, n_samples),
        'login_hour': np.random.randint(0, 24, n_samples),
        'device_changed': np.random.binomial(1, 0.15, n_samples),
        'country_changed': np.random.binomial(1, 0.05, n_samples),
    }
    
    df = pd.DataFrame(data)
    
    # Compute fraud label
    fraud_score = (
        df['failed_attempts'] * 10 +
        (df['ip_changed'] * 20) +
        (df['device_changed'] * 15) +
        (df['country_changed'] * 25) +
        ((df['login_hour'] < 6) | (df['login_hour'] > 22)).astype(int) * 10 +
        np.clip(df['hours_since_last_login'] / 24 * 5, 0, 20)
    )
    
    df['is_fraud'] = (fraud_score > 40).astype(int)
    
    # Inject some noise
    noise_idx = np.random.choice(n_samples, size=int(n_samples * 0.05), replace=False)
    df.loc[noise_idx, 'is_fraud'] = 1 - df.loc[noise_idx, 'is_fraud']
    
    return df

if __name__ == '__main__':
    df = generate_synthetic_data()
    df.to_csv('training_data.csv', index=False)
    print(f"Generated {len(df)} samples")
    print(f"Fraud rate: {df['is_fraud'].mean():.2%}")