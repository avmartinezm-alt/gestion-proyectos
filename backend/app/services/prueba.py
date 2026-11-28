import pandas as pd

pd.set_option("display.max_columns", None)
pd.set_option("display.width", 250)

df = pd.read_csv(r"C:\Users\PC\Desktop\PROYECTO GESTION DE PY\backend\data\uploads\DATASET_Denuncias Policiales_2026.csv", encoding="utf-8")
sjl = df[df["UBIGEO_HECHO"] == 150132]
clave = ["ANIO_REGISTRO", "MES_REGISTRO", "UBIGEO_HECHO", "P_MODALIDADES"]

dup = sjl[sjl.duplicated(subset=clave, keep=False)].sort_values(clave)
print("Duplicados en SJL:", len(dup))
print(dup.to_string())