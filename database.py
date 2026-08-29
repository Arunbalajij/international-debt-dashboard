import pandas as pd
import numpy as np
import mysql.connector

# 1. Load Datasets
df_data = pd.read_csv('IDS_ALLCountries_Data_Updated.csv', low_memory=False)
df_country = pd.read_csv('IDS_CountryMetaData.csv', encoding='latin1', low_memory=False)

# 2. Clean Whitespaces & Standardize Strings
df_data['Country Code'] = df_data['Country Code'].astype(str).str.strip()
df_data['Series Code'] = df_data['Series Code'].astype(str).str.strip()
df_data['Series Name'] = df_data['Series Name'].astype(str).str.strip()
df_country['Code'] = df_country['Code'].astype(str).str.strip()

# FILTER OUT INVALID / NULL SERIES CODES (Crucial Step)
df_data = df_data[
    df_data['Series Code'].notna() & 
    (df_data['Series Code'] != '') & 
    (df_data['Series Code'] != 'nan')
].copy()

# Prepare Dimension Dataframes
df_country_clean = df_country[df_country['Region'].notna() & (df_country['Region'] != 'Aggregates')].copy()
df_countries_dim = df_country_clean[['Code', 'Table Name', 'Region', 'Income Group']].drop_duplicates()
df_indicators_dim = df_data[['Series Code', 'Series Name']].dropna().drop_duplicates()

# Replace NaNs in optional metadata with None (translates to SQL NULL for non-primary key columns)
df_countries_dim = df_countries_dim.replace({np.nan: None})
df_indicators_dim = df_indicators_dim.replace({np.nan: None})

# 3. Prepare Fact Dataframe
year_cols = [str(y) for y in range(2000, 2024)]
df_data_filtered = df_data[df_data['Country Code'].isin(df_countries_dim['Code'])].copy()

df_fact = pd.melt(
    df_data_filtered,
    id_vars=['Country Code', 'Series Code'],
    value_vars=year_cols,
    var_name='year',
    value_name='debt_value'
)
df_fact['year'] = df_fact['year'].astype(int)
df_fact['debt_value'] = pd.to_numeric(df_fact['debt_value'], errors='coerce')

# Drop missing values
df_fact = df_fact.dropna(subset=['debt_value', 'Series Code', 'Country Code'])

# 4. MySQL Database Connection & Insertion
db_config = {
    'host': 'localhost',
    'user': 'root',
    'password': 'root',
    'database': 'internationaldebtdb'
}

conn = mysql.connector.connect(**db_config)
cursor = conn.cursor()

# Insert Countries
insert_countries = """
INSERT INTO Countries (country_code, country_name, region, income_group)
VALUES (%s, %s, %s, %s)
ON DUPLICATE KEY UPDATE country_name=VALUES(country_name);
"""
cursor.executemany(insert_countries, df_countries_dim.values.tolist())

# Insert Indicators
insert_indicators = """
INSERT INTO Indicators (series_code, series_name)
VALUES (%s, %s)
ON DUPLICATE KEY UPDATE series_name=VALUES(series_name);
"""
cursor.executemany(insert_indicators, df_indicators_dim.values.tolist())

# Insert Fact Debt Data in Chunks
insert_debt = """
INSERT INTO DebtData (country_code, series_code, year, debt_value)
VALUES (%s, %s, %s, %s)
ON DUPLICATE KEY UPDATE debt_value=VALUES(debt_value);
"""
fact_records = df_fact.values.tolist()
chunk_size = 10000

for i in range(0, len(fact_records), chunk_size):
    cursor.executemany(insert_debt, fact_records[i:i + chunk_size])

conn.commit()
cursor.close()
conn.close()
print("Database populated successfully without NULL primary key errors!")