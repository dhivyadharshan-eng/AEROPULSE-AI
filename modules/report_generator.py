from io import StringIO
def report_csv(frame):
    out=StringIO(); frame.to_csv(out,index=False); return out.getvalue().encode("utf-8")
