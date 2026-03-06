"""
Database initialization for DFT Functional Search Agent
Automatically uses datatype_ranks.txt
"""
import pandas as pd
import sqlite3
import os
from pathlib import Path

def init_database():
    """
    Initialize SQLite database from datatype_ranks.txt automatically
    """
    data_file = 'datatype_ranks.txt'
    db_file = 'database/dft_database.db'
    
    print(f"🔍 Looking for {data_file}...")
    
    # Check if file exists
    if not os.path.exists(data_file):
        print(f"❌ ERROR: {data_file} not found in current directory!")
        print(f"Current directory: {os.getcwd()}")
        print("Please ensure datatype_ranks.txt is in the same folder as this script.")
        return None
    
    print(f"✅ Found {data_file}")
    print(f"Initializing database from {data_file}...")
    
    # Create database directory if it doesn't exist
    db_path = Path(db_file)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    
    # Read the data file
    try:
        # Try tab separator first (your file appears to be tab-separated)
        df = pd.read_csv(data_file, sep='\t', skipinitialspace=True, encoding='utf-8')
        print(f"✅ Read file with tab separator")
    except Exception as e:
        try:
            # Fall back to whitespace separator
            df = pd.read_csv(data_file, sep='\s+', skipinitialspace=True, encoding='utf-8')
            print(f"✅ Read file with whitespace separator")
        except Exception as e2:
            print(f"❌ Error reading file: {e}")
            print(f"Fallback also failed: {e2}")
            return None
    
    # Clean column names (remove whitespace)
    df.columns = df.columns.str.strip()
    
    # Convert any numeric columns properly
    for col in df.columns[5:]:  # Assuming first 5 columns are metadata
        try:
            df[col] = pd.to_numeric(df[col], errors='coerce')
        except:
            pass  # Leave as is if conversion fails
    
    print(f"📊 Found columns: {list(df.columns)}")
    print(f"📊 Found {len(df)} functionals")
    
    # Connect to SQLite database
    conn = sqlite3.connect(db_file)
    
    # Save to database
    df.to_sql('functionals', conn, if_exists='replace', index=False)
    
    # Create indexes for better performance
    cursor = conn.cursor()
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_functional ON functionals(Functional)")
    
    conn.commit()
    conn.close()
    
    print(f"✅ Database initialized successfully at {db_file}")
    
    return df

if __name__ == "__main__":
    init_database()
