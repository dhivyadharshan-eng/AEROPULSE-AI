import numpy as np
import pandas as pd
from modules.prediction import make_supervised, train_and_predict
def test_supervised_target_is_next_day_and_model_returns_metrics():
    dates=pd.date_range("2024-01-01",periods=80,tz="UTC")
    frame=pd.DataFrame({"timestamp":dates,"pm25":30+np.sin(np.arange(80)/4)*9+np.arange(80)*.1})
    data=make_supervised(frame)
    assert data.iloc[0].target==frame.pm25.iloc[2]
    result=train_and_predict(frame,threshold=35)
    assert result is not None and result["prediction"]>=0
    assert "MAE" in result["metrics"]["regression"]["Linear Regression"]
