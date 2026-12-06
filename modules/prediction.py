"""Chronological holdout ML with past-only daily lag features."""
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score, accuracy_score, precision_score, recall_score, f1_score, confusion_matrix

def make_supervised(df):
    d=df.dropna(subset=["timestamp","pm25"]).sort_values("timestamp").copy()
    d=d.set_index("timestamp").pm25.resample("D").mean().dropna().to_frame("pm25")
    for lag in (1,2,3): d[f"lag_{lag}"]=d.pm25.shift(lag)
    d["rolling_7"]=d.pm25.shift(1).rolling(7,min_periods=3).mean()
    d["dow"]=d.index.day_of_week; d["month"]=d.index.month; d["target"]=d.pm25.shift(-1)
    return d.dropna(subset=["lag_1","target"])

def train_and_predict(df, threshold=60):
    data=make_supervised(df)
    if len(data)<12: return None
    feature=[c for c in data if c not in ("pm25","target")]
    cut=max(8,int(len(data)*.8)); cut=min(cut,len(data)-1); train=data.iloc[:cut]; test=data.iloc[cut:]
    regressors={"Linear Regression":make_pipeline(SimpleImputer(),StandardScaler(),LinearRegression()),"Random Forest Regressor":make_pipeline(SimpleImputer(),RandomForestRegressor(n_estimators=160,min_samples_leaf=2,random_state=42))}
    scores={}; fitted={}
    for name,model in regressors.items():
        model.fit(train[feature],train.target); pred=model.predict(test[feature]); fitted[name]=model
        scores[name]={"MAE":float(mean_absolute_error(test.target,pred)),"RMSE":float(np.sqrt(mean_squared_error(test.target,pred))),"R²":float(r2_score(test.target,pred)) if len(test)>1 else None}
    best=min(scores,key=lambda n:scores[n]["MAE"]); cls=(data.target>=threshold).astype(int); labels=cls.iloc[:cut]
    classifier=None; cls_scores={}
    if labels.nunique()>1:
        classifier=make_pipeline(SimpleImputer(),StandardScaler(),LogisticRegression(class_weight="balanced",max_iter=1000))
        classifier.fit(train[feature],labels); yhat=classifier.predict(test[feature]); ytrue=cls.iloc[cut:]
        cls_scores={"accuracy":float(accuracy_score(ytrue,yhat)),"precision":float(precision_score(ytrue,yhat,zero_division=0)),"recall":float(recall_score(ytrue,yhat,zero_division=0)),"f1":float(f1_score(ytrue,yhat,zero_division=0)),"confusion_matrix":confusion_matrix(ytrue,yhat,labels=[0,1]).tolist()}
    final=fitted[best]; final.fit(data[feature],data.target)
    next_row=data.iloc[[-1]][feature].copy(); next_row.index=pd.DatetimeIndex([data.index[-1]+pd.Timedelta(1,unit="D")])
    prediction=max(0,float(final.predict(next_row)[0])); prob=None
    if classifier is not None:
        classifier.fit(data[feature],cls); prob=float(classifier.predict_proba(next_row)[0][list(classifier.classes_).index(1)])
    return {"prediction":prediction,"probability":prob,"regressor":best,"metrics":{"regression":scores,"classification":cls_scores,"holdout_rows":len(test),"training_rows":len(train),"threshold_ug_m3":threshold},"target_date":str(data.index[-1].date()+pd.Timedelta(1,unit="D"))}
