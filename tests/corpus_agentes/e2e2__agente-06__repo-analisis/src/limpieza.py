import pandas as pd


def limpiar(df: pd.DataFrame) -> pd.DataFrame:
    df = df.dropna(subset=["importe"])
    df["importe"] = df["importe"].astype(float)
    return df[df["importe"] > 0]

def ventas_por_mes(df):
    return df.groupby("mes")["importe"].sum()
