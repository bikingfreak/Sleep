import pandas as pd
import matplotlib.pyplot as plt
import numpy as np
import pymysql

# --- 1. CONFIGURATION ---

# **IMPORTANT: REPLACE with your actual database credentials**
DB_HOST = 'localhost'
DB_USER = 'root'
DB_PASS = '1234go'
DB_NAME = 'cycling_log'
TABLE_NAME = 'sleep_data' # <--- ADD your table name here
TARGET_SLEEP_HOURS = 7
OUTPUT_FILE_PATH = '/var/www/html/sleep_comparison_chart.png'


# --- 2. DATA QUERY (Replaces pd.read_csv) ---

def query_raw_data_from_mysql():
    """Connects to MySQL and executes the query."""
    print("Attempting to connect to MySQL database...")
    try:
        # Establish connection
        conn = pymysql.connect(
            host=DB_HOST,
            user=DB_USER,
            password=DB_PASS,
            database=DB_NAME
        )
        
        # NOTE: Select the required raw columns
        sql_query = f"""
        SELECT watch, date, sleep_hours, sleep_score 
        FROM {TABLE_NAME} 
        ORDER BY date ASC, watch ASC;
        """
        
        # Load the results directly into a Pandas DataFrame
        df_raw = pd.read_sql(sql_query, conn)
        
        conn.close()
        print("Successfully queried data from MySQL.")
        return df_raw
    
    except Exception as e:
        print(f"Error querying database. Ensure MySQL is running and credentials are correct.")
        raise e


# --- 3. DATA CLEANING AND PIVOTING ---

def clean_and_pivot_data(df_raw):
    
    # Standardize and clean column names
    df_raw.columns = df_raw.columns.str.lower().str.replace(' ', '_')
    
    # Aggressively clean the 'watch' column (Fix for whitespace/case issues)
    df_raw['watch'] = df_raw['watch'].astype(str).str.strip()
    
    # *** ROBUST TIME CONVERSION FIX ***
    # 1. Convert the 'sleep_hours' column to timedelta objects
    df_raw['sleep_hours_delta'] = pd.to_timedelta(df_raw['sleep_hours'].astype(str))
    # 2. Convert timedelta to total hours (float)
    df_raw['sleep_hours_float'] = df_raw['sleep_hours_delta'].dt.total_seconds() / 3600
    
    # Ensure Date is in datetime format
    df_raw['date'] = pd.to_datetime(df_raw['date'], errors='coerce')
    
    # Drop any duplicates (e.g., naps/overwrites) before pivot
    df_raw.drop_duplicates(subset=['date', 'watch'], keep='last', inplace=True)
    
    # Pivot the data
    df_pivot = df_raw.pivot(
        index='date', 
        columns='watch', 
        values=['sleep_hours_float']
    ).reset_index()
    
    # Flatten column multi-index and rename
    df_pivot.columns = ['Date', 'Fitbit Sleep (hrs)', 'iWatch Sleep (hrs)'] 
    
    # Final formatting
    df_pivot['Date'] = df_pivot['Date'].dt.strftime('%Y-%m-%d')
    
    # *** DIAGNOSTIC STEP ***
    print(f"\n--- DIAGNOSTIC: Final Plotting Data (Head) ---")
    print(df_pivot.head())
    
    return df_pivot


# --- 4. PLOTTING ---

def plot_sleep_data(df, target_sleep_hours, output_path):
    
    # Prepare data for grouped bar chart
    dates = df['Date'].str.replace(r'\d{4}-', '', regex=True)
    fitbit_hrs = df['Fitbit Sleep (hrs)']
    iwatch_hrs = df['iWatch Sleep (hrs)']

    fig, ax = plt.subplots(figsize=(10, 6))
    bar_width = 0.35
    r1 = np.arange(len(dates))
    r2 = r1 + bar_width

    # Create bars
    rects1 = ax.bar(r1, fitbit_hrs, color='teal', width=bar_width, edgecolor='grey', label='Fitbit Sleep (hrs)')
    rects2 = ax.bar(r2, iwatch_hrs, color='gold', width=bar_width, edgecolor='grey', label='iWatch Sleep (hrs)')

    # Add labels and title
    ax.set_xlabel('Date (MM-DD)', fontweight='bold')
    ax.set_ylabel('Total Sleep Hours', fontweight='bold')
    ax.set_title('Comparison of Total Sleep Hours: Fitbit vs. iWatch', fontweight='bold')
    ax.set_xticks(r1 + bar_width / 2)
    ax.set_xticklabels(dates)

    # Add target line
    ax.axhline(y=target_sleep_hours, color='r', linestyle='--', linewidth=1, label=f'{target_sleep_hours}-Hour Target')

    # Function to add text labels on bars
    def add_labels(rects):
        for rect in rects:
            height = rect.get_height()
            ax.text(rect.get_x() + rect.get_width() / 2., height + 0.1,
                    f'{height:.2f}',
                    ha='center', va='bottom', fontsize=9)

    add_labels(rects1)
    add_labels(rects2)

    # Set y-axis limit and legend
    ax.set_ylim(0, 9)
    ax.legend(loc='lower left')

    # Save the plot
    plt.savefig(output_path)
    print(f"\nSuccess! Chart saved to: {output_path}")


# --- 5. MAIN EXECUTION ---
if __name__ == "__main__":
    try:
        # Step 1: Query raw data directly from MySQL
        df_raw = query_raw_data_from_mysql()
        
        # Step 2: Clean, transform, and pivot the data
        df_plot_ready = clean_and_pivot_data(df_raw)
        
        # Step 3: Plot and save the chart
        plot_sleep_data(df_plot_ready, TARGET_SLEEP_HOURS, OUTPUT_FILE_PATH)
        
    except Exception as e:
        print(f"\nFATAL ERROR: Script execution failed.")
        print(f"Error details: {e}")
