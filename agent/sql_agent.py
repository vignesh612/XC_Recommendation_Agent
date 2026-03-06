"""
Main SQL Agent for DFT Functional Search
Optimized for Python 3.13.11 with proper asyncio handling
"""
import sqlite3
import pandas as pd
import asyncio
from ollama import chat
import re
from typing import Optional, Tuple, Dict, Any
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class DFTSQLAgent:
    """
    Main agent that uses LLM to convert questions to SQL and execute them
    Python 3.13 compatible with proper async event loop handling
    """
    
    def __init__(self, db_path='database/dft_database.db', llm_model='llama3.1:8b'):
        self.db_path = db_path
        self.llm_model = llm_model
        self.table_info = self._get_table_info()
        self._setup_event_loop()
        
    def _setup_event_loop(self):
        """
        Fix for Python 3.13 asyncio issue with Streamlit
        Addresses: https://github.com/streamlit/streamlit/issues/12004
        """
        try:
            # Check if there's a running event loop
            loop = asyncio.get_running_loop()
        except RuntimeError:
            # No running loop, create a new one
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
        
    def _get_table_info(self) -> Dict[str, Any]:
        """
        Get database schema information with proper SQLite handling
        SQLite is built into Python 3.13 standard library
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Get column info
        cursor.execute("PRAGMA table_info(functionals)")
        columns = cursor.fetchall()
        
        # Get sample data for context
        cursor.execute("SELECT * FROM functionals LIMIT 3")
        samples = cursor.fetchall()
        
        conn.close()
        
        # Format column description
        col_names = [col[1] for col in columns]
        col_description = "\n".join([f"  - {col}" for col in col_names])
        
        # Create sample data string
        sample_str = "\n".join([str(sample) for sample in samples])
        
        return {
            'columns': col_names,
            'description': col_description,
            'samples': sample_str
        }
    
    def generate_sql(self, question: str) -> str:
        """
        Convert natural language question to SQL using LLM
        """
        # SQL generation prompt
        prompt = f"""You are an expert in converting natural language questions into SQL queries for a database of Density Functional Theory (DFT) functionals.

DATABASE SCHEMA:
Table name: functionals
Columns:
{self.table_info['description']}

RULES:
1. Generate ONLY the SQL query, no explanations
2. Use exact column names as shown above
3. For ranking questions, use ORDER BY with appropriate columns (lower numbers = better rankings)
4. Always select the Functional column along with any other columns
5. For "top" or "best" queries, use ORDER BY ... ASC LIMIT N
6. For comparison queries, use WHERE Functional IN ('name1', 'name2')
7. For property searches, use appropriate WHERE clauses

USER QUESTION: {question}

SQL QUERY:"""
        
        try:
            response = chat(model=self.llm_model, messages=[
                {'role': 'system', 'content': 'You are a SQL expert. Return only the SQL query, no explanations.'},
                {'role': 'user', 'content': prompt}
            ])
            
            sql_query = response['message']['content'].strip()
            
            # Clean up the SQL (remove markdown, etc.)
            sql_query = re.sub(r'```sql\n|```\n|```', '', sql_query)
            sql_query = sql_query.strip()
            
            return sql_query
            
        except Exception as e:
            logger.error(f"Error generating SQL: {e}")
            # Fallback to simple query if LLM fails
            return self._generate_fallback_sql(question)
    
    def _generate_fallback_sql(self, question: str) -> str:
        """
        Generate simple SQL without LLM as fallback
        """
        question_lower = question.lower()
        
        # Simple pattern matching
        if 'top' in question_lower or 'best' in question_lower:
            # Extract property name
            for col in self.table_info['columns'][5:]:  # Skip first 5 metadata columns
                if col.lower() in question_lower:
                    return f"SELECT Functional, {col} FROM functionals ORDER BY {col} ASC LIMIT 5"
        
        elif 'compare' in question_lower:
            return "SELECT * FROM functionals WHERE Functional IN ('B3LYP', 'B3PW91')"
        
        # Default
        return "SELECT * FROM functionals LIMIT 10"
    
    def execute_sql(self, query: str) -> Tuple[Optional[pd.DataFrame], Optional[str]]:
        """
        Execute SQL query and return results as DataFrame
        Returns (dataframe, error_message)
        """
        try:
            conn = sqlite3.connect(self.db_path)
            
            # Use pandas with proper type handling
            df = pd.read_sql_query(query, conn)
            
            conn.close()
            return df, None
            
        except sqlite3.Error as e:
            error_msg = f"SQLite error: {str(e)}"
            logger.error(error_msg)
            return None, error_msg
        except Exception as e:
            error_msg = f"Execution error: {str(e)}"
            logger.error(error_msg)
            return None, error_msg
    
    def validate_and_fix_query(self, query: str, error: str) -> str:
        """
        Simple query fixing without requiring LLM
        """
        fixed = query
        
        # Fix common issues
        if "no such column" in error.lower():
            # Extract the bad column name
            match = re.search(r"no such column: (\w+)", error)
            if match:
                bad_col = match.group(1)
                # Check if it's actually a value that needs quotes
                if bad_col in [f[0] for f in self.table_info['columns']]:
                    # It is a column name, maybe typo
                    for correct_col in self.table_info['columns']:
                        if bad_col.lower() in correct_col.lower():
                            fixed = fixed.replace(bad_col, correct_col)
                            break
                else:
                    # It's probably a value that needs quotes
                    fixed = fixed.replace(f" {bad_col}", f" '{bad_col}'")
        
        # Fix missing table name
        if "no such table" in error.lower():
            if "FROM" in fixed and "functionals" not in fixed.lower():
                fixed = fixed.replace("FROM ", "FROM functionals ")
        
        return fixed
    
    def ask(self, question: str) -> Dict[str, Any]:
        """
        Main method to ask a question and get answer
        Returns dict with query, results, and formatted answer
        """
        # Generate SQL
        sql_query = self.generate_sql(question)
        logger.info(f"Generated SQL: {sql_query}")
        
        # Execute with retry logic
        df, error = self.execute_sql(sql_query)
        
        # If error, try to fix and retry once
        if error:
            logger.warning(f"Initial execution failed: {error}")
            fixed_query = self.validate_and_fix_query(sql_query, error)
            if fixed_query != sql_query:
                logger.info(f"Fixed query: {fixed_query}")
                df, error = self.execute_sql(fixed_query)
                if not error:
                    sql_query = fixed_query
        
        # Prepare response
        result = {
            'question': question,
            'query': sql_query,
            'dataframe': df,
            'error': error
        }
        
        # Add formatted answer if successful
        if df is not None and not df.empty:
            result['answer'] = self._format_answer(question, df)
        else:
            result['answer'] = f"I couldn't find an answer. {error if error else 'No results found.'}"
        
        return result
    
    def _format_answer(self, question: str, df: pd.DataFrame) -> str:
        """
        Format the results into a human-readable answer
        """
        if len(df) == 0:
            return "No results found."
        
        # Simple formatting based on question type
        question_lower = question.lower()
        
        if 'top' in question_lower or 'best' in question_lower:
            prop = df.columns[1] if len(df.columns) > 1 else 'property'
            response = f"Here are the top {len(df)} functionals:\n\n"
            for i, row in df.iterrows():
                functional = row['Functional']
                value = row[prop] if prop in row else 'N/A'
                response += f"  {i+1}. **{functional}** (rank: {value})\n"
            return response
        
        elif 'compare' in question_lower:
            response = "Here's the comparison:\n\n"
            return response + df.to_string(index=False)
        
        else:
            # General response
            return f"I found {len(df)} results:\n\n{df.to_string(index=False)}"
