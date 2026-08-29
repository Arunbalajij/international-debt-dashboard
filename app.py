import streamlit as st
import pandas as pd
import plotly.express as px
from sqlalchemy import create_engine, text
import urllib.parse

# --- Streamlit Page Setup ---
st.set_page_config(
    page_title="MySQL Debt Statistics Dashboard",
    page_icon="🗄️",
    layout="wide"
)

st.title("🌐 MySQL-Powered International Debt Statistics Dashboard")

# --- 1. Database Connection Configuration ---
st.sidebar.header("🔌 MySQL Connection Settings")

db_user = st.sidebar.text_input("MySQL User", value="root")
db_password = st.sidebar.text_input("MySQL Password", value="root", type="password")
db_host = st.sidebar.text_input("Host", value="localhost")
db_port = st.sidebar.text_input("Port", value="3306")
db_name = st.sidebar.text_input("Database Name", value="InternationalDebtDB")

@st.cache_resource
def get_mysql_engine(user, password, host, port, database):
    """Establishes a cached SQLAlchemy connection to the MySQL database."""
    encoded_password = urllib.parse.quote_plus(password)
    connection_url = f"mysql+mysqlconnector://{user}:{encoded_password}@{host}:{port}/{database}"
    return create_engine(connection_url, pool_pre_ping=True)

try:
    engine = get_mysql_engine(db_user, db_password, db_host, db_port, db_name)
    
    # --- 2. Helper Functions to Fetch Dropdown Metadata ---
    @st.cache_data
    def fetch_filter_metadata():
        with engine.connect() as conn:
            countries_df = pd.read_sql(text("SELECT DISTINCT country_name FROM Countries ORDER BY country_name"), conn)
            indicators_df = pd.read_sql(text("SELECT DISTINCT series_name, series_code FROM Indicators ORDER BY series_name"), conn)
            years_df = pd.read_sql(text("SELECT DISTINCT year FROM DebtData ORDER BY year ASC"), conn)
            
        return (
            countries_df['country_name'].tolist(),
            indicators_df.set_index('series_name')['series_code'].to_dict(),
            years_df['year'].tolist()
        )

    country_list, indicator_dict, year_list = fetch_filter_metadata()
    indicator_list = sorted(list(indicator_dict.keys()))

    # --- Sidebar Navigation ---
    st.sidebar.markdown("---")
    st.sidebar.header("📊 Analysis Navigation")
    analysis_mode = st.sidebar.radio(
        "Select Dashboard View",
        ["Country-Wise Analysis", "Indicator-Wise Comparison", "Yearly Aggregations"]
    )

    # --- VIEW 1: COUNTRY-WISE ANALYSIS ---
    if analysis_mode == "Country-Wise Analysis":
        st.header("📌 Country Debt Profile")
        
        col_c1, col_c2 = st.columns(2)
        with col_c1:
            selected_country = st.selectbox("Select Country", country_list, index=0)
        with col_c2:
            # Set default indicator to total debt stock if available
            default_ind = [i for i in indicator_list if "External debt stocks, total" in i]
            selected_indicators = st.multiselect(
                "Select Indicators", 
                indicator_list, 
                default=default_ind if default_ind else ([indicator_list[0]] if indicator_list else [])
            )

        if selected_indicators:
            series_codes = [indicator_dict[ind] for ind in selected_indicators]
            
            # Dynamic named parameter placeholders to handle single or multiple indicators safely
            placeholders = ", ".join([f":code_{i}" for i in range(len(series_codes))])
            
            query = f"""
            SELECT 
                c.country_name,
                c.region,
                c.income_group,
                i.series_name,
                d.year,
                d.debt_value
            FROM DebtData d
            JOIN Countries c ON d.country_code = c.country_code
            JOIN Indicators i ON d.series_code = i.series_code
            WHERE c.country_name = :country
              AND d.series_code IN ({placeholders})
            ORDER BY d.year ASC
            """
            
            params = {'country': selected_country}
            for i, code in enumerate(series_codes):
                params[f'code_{i}'] = code

            with engine.connect() as conn:
                df_country = pd.read_sql(text(query), conn, params=params)

            if not df_country.empty:
                # Metric Summary Cards
                m1, m2, m3 = st.columns(3)
                max_year = max(year_list) if year_list else 2026
                df_latest = df_country[df_country['year'] == max_year]

                with m1:
                    if not df_latest.empty:
                        selected_names = df_latest['series_name'].tolist()
                        is_years = any('years' in name.lower() for name in selected_names)
                        is_percent = any('%' in name or 'pct' in name.lower() for name in selected_names)
                        
                        latest_val = df_latest['debt_value'].sum()
                        
                        if is_years:
                            formatted_val = f"{latest_val:,.1f} Years"
                        elif is_percent:
                            formatted_val = f"{latest_val:,.2f}%"
                        else:
                            formatted_val = f"${latest_val:,.0f}"
                            
                        st.metric(f"Total Selected Value ({max_year})", formatted_val)
                    else:
                        st.metric(f"Total Selected Value ({max_year})", "N/A")

                with m2:
                    st.metric("Region", df_country['region'].iloc[0])
                with m3:
                    st.metric("Income Group", df_country['income_group'].iloc[0])

                # Interactive Line Plot
                fig_line = px.line(
                    df_country, 
                    x='year', 
                    y='debt_value', 
                    color='series_name', 
                    markers=True,
                    title=f"Debt Metrics Trend for {selected_country} (2000–{max_year})",
                    labels={'debt_value': 'Value', 'year': 'Year'}
                )
                fig_line.update_layout(hovermode="x unified", legend=dict(orientation="h", y=-0.2))
                st.plotly_chart(fig_line, use_container_width=True)
            else:
                st.warning("No records found for the selected parameters.")

    # --- VIEW 2: INDICATOR-WISE COMPARISON ---
    elif analysis_mode == "Indicator-Wise Comparison":
        st.header("📊 Indicator-Wise Global Rankings & Regional Distributions")
        
        col_i1, col_i2, col_i3 = st.columns(3)
        with col_i1:
            selected_indicator_name = st.selectbox("Select Indicator", indicator_list)
        with col_i2:
            default_yr_idx = len(year_list) - 1 if year_list else 0
            selected_year = st.selectbox("Select Year", year_list, index=default_yr_idx)
        with col_i3:
            top_n = st.slider("Top N Countries", 5, 25, 10)

        selected_code = indicator_dict[selected_indicator_name]

        top_query = """
        SELECT 
            c.country_name,
            c.income_group,
            d.debt_value
        FROM DebtData d
        JOIN Countries c ON d.country_code = c.country_code
        WHERE d.series_code = :code 
          AND d.year = :year
        ORDER BY d.debt_value DESC
        LIMIT :limit
        """
        
        region_query = """
        SELECT 
            c.region,
            d.debt_value
        FROM DebtData d
        JOIN Countries c ON d.country_code = c.country_code
        WHERE d.series_code = :code 
          AND d.year = :year
        """

        with engine.connect() as conn:
            df_top = pd.read_sql(text(top_query), conn, params={'code': selected_code, 'year': selected_year, 'limit': top_n})
            df_region = pd.read_sql(text(region_query), conn, params={'code': selected_code, 'year': selected_year})

        col_p1, col_p2 = st.columns(2)
        with col_p1:
            fig_bar = px.bar(
                df_top, 
                x='debt_value', 
                y='country_name', 
                color='income_group',
                orientation='h',
                title=f"Top {top_n} Borrowers in {selected_year}",
                labels={'debt_value': 'Value', 'country_name': 'Country'},
                color_discrete_sequence=px.colors.qualitative.Set2
            )
            fig_bar.update_layout(yaxis={'categoryorder': 'total ascending'})
            st.plotly_chart(fig_bar, use_container_width=True)

        with col_p2:
            fig_box = px.box(
                df_region, 
                x='region', 
                y='debt_value', 
                color='region',
                log_y=True,
                title=f"Regional Log Scale Distribution ({selected_year})",
                labels={'debt_value': 'Value (Log)'}
            )
            fig_box.update_layout(xaxis_tickangle=-45, showlegend=False)
            st.plotly_chart(fig_box, use_container_width=True)

    # --- VIEW 3: YEARLY AGGREGATIONS ---
    elif analysis_mode == "Yearly Aggregations":
        st.header("📈 Time-Series Aggregations via MySQL `GROUP BY`")
        
        col_a1, col_a2 = st.columns(2)
        with col_a1:
            selected_indicator_name = st.selectbox("Select Debt Metric", indicator_list)
        with col_a2:
            group_by_option = st.radio("Group Aggregations By", ["income_group", "region"])

        selected_code = indicator_dict[selected_indicator_name]

        agg_query = f"""
        SELECT 
            c.{group_by_option} AS category,
            d.year,
            SUM(d.debt_value) AS total_debt
        FROM DebtData d
        JOIN Countries c ON d.country_code = c.country_code
        WHERE d.series_code = :code
        GROUP BY c.{group_by_option}, d.year
        ORDER BY d.year ASC
        """
        
        with engine.connect() as conn:
            df_agg = pd.read_sql(text(agg_query), conn, params={'code': selected_code})

        fig_area = px.area(
            df_agg, 
            x='year', 
            y='total_debt', 
            color='category',
            title=f"SQL `SUM()` Trend: {selected_indicator_name} grouped by {group_by_option.upper()}",
            labels={'total_debt': 'Total Value', 'year': 'Year'},
            color_discrete_sequence=px.colors.qualitative.Pastel
        )
        st.plotly_chart(fig_area, use_container_width=True)

except Exception as e:
    st.error(f"❌ Failed to connect to MySQL database: {e}")
    st.info("Please verify your MySQL credentials in the sidebar and ensure the database server is running.")