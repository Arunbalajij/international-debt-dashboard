CREATE DATABASE IF NOT EXISTS InternationalDebtDB;
USE InternationalDebtDB;

-- 1. Create Countries Table
CREATE TABLE IF NOT EXISTS Countries (
    country_code VARCHAR(10) PRIMARY KEY,
    country_name VARCHAR(150) NOT NULL,
    region VARCHAR(100),
    income_group VARCHAR(100)
);

-- 2. Create Indicators Table
CREATE TABLE IF NOT EXISTS Indicators (
    series_code VARCHAR(50) PRIMARY KEY,
    series_name VARCHAR(255) NOT NULL,
    topic VARCHAR(255)

    
    
    
);

-- 3. Create Fact Table (DebtData)
CREATE TABLE IF NOT EXISTS DebtData (
    country_code VARCHAR(10),
    series_code VARCHAR(50),
    year INT NOT NULL,
    debt_value DOUBLE,
    PRIMARY KEY (country_code, series_code, year),
    FOREIGN KEY (country_code) REFERENCES Countries(country_code) ON DELETE CASCADE,
    FOREIGN KEY (series_code) REFERENCES Indicators(series_code) ON DELETE CASCADE
);


select * from countries;
select * from debtdata;
select * from indicators;