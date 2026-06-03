# Smart Embedded Predictive Maintenance System
Predicts Remaining Useful Life (RUL) of aircraft turbofan engines using LSTM deep
learning. Built on the NASA C-MAPSS benchmark dataset.
## Results
- FDOO1: RMSE = 12.58 cycles (competitive with IEEE state-of-the-art)
- FDOO4: RMSE = 17-18 cycles (6 operating conditions, 2 fault modes)
## Features
- Complete preprocessing pipeline with K-Means operating condition clustering
- 3-layer LSTM with BatchNormalization and Dropout
- Comparison with Random Forest and XGBoost baselines
- Interactive Streamlit monitoring dashboard
- TensorFlow Lite deployment simulation (Raspberry Pi)
## Stack
Python - TensorFlow/Keras - Scikit-learn - XGBoost - Streamlit - TFLite
## Quick Start
pip install -r requirements.txt
jupyter notebook notebooks/03_LSTM Model.ipynb # Train model
streamlit run dashboard/app.py # Launch dashboard 
