# Logistic Regression Component

Install:
pip install pandas scikit-learn statsmodels pyarrow

Run tests:
python -m unittest test_logistic_model -v

Run model on midterm subset (top 10 origins, Jan to Mar 2025):
python logistic_model.py --data full_data_25q1_26q2.parquet

Outputs are saved to reports/logistic/.