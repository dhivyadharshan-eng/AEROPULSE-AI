import pandas as pd
from modules.data_ingestion import normalize_csv
from modules.hotspot_detection import rank_hotspots
from modules.trend_analysis import daily_trend
def test_csv_cleaning_mapping_and_duplicate_removal():
    raw=pd.DataFrame({"when":["2024-01-01","2024-01-01","bad"],"site":["A","A","B"],"fine":["12","12","-1"]})
    data,issues=normalize_csv(raw,{"timestamp":"when","station":"site","pm25":"fine"})
    assert len(data)==1 and issues["duplicates_removed"]==1
def test_hotspot_ranking_and_daily_trend():
    df=pd.DataFrame({"station":["A","A","B"],"pm25":[20,80,50],"timestamp":pd.to_datetime(["2024-01-01","2024-01-02","2024-01-01"],utc=True)})
    assert rank_hotspots(df,60).iloc[0].station=="A"
    assert len(daily_trend(df))==2
