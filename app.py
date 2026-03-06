"""
Ultra-Focused DFT Chatbot - Only answers DFT functional questions
Ignores everything else
"""
import streamlit as st
import pandas as pd
import sqlite3
import os
import re

# Page config
st.set_page_config(
    page_title="DFT Chat",
    page_icon="⚛️",
    layout="centered"
)

# Initialize database
@st.cache_data
def init_db():
    """Load data into SQLite"""
    if not os.path.exists('datatype_ranks.txt'):
        return None
    
    df = pd.read_csv('datatype_ranks.txt', sep='\t')
    df.columns = df.columns.str.strip()
    
    conn = sqlite3.connect('dft.db')
    df.to_sql('functionals', conn, if_exists='replace', index=False)
    conn.close()
    return df

# Comprehensive list of DFT-related terms
DFT_KEYWORDS = {
    # Functional names (partial matching)
    'functionals': ['b3lyp', 'b3pw91', 'b3p86', 'pbe', 'bp86', 'pw91', 'lyp', 'gga', 'hybrid'],
    
    # Property names
    'properties': ['nced', 'ncec', 'ncd', 'ie', 'id', 'tce', 'tcd', 'bh', 'cx'],
    
    # DFT terminology
    'terms': [
        'dft', 'density', 'functional', 'theory', 'exchange', 'correlation',
        'dispersion', 'd2', 'd3', 'd3bj', 'd3m', 'vv10', 'nl', 'gga', 'hybrid',
        'rank', 'ranking', 'performance', 'accuracy', 'error'
    ],
    
    # Query types
    'queries': [
        'top', 'best', 'worst', 'compare', 'vs', 'versus', 'show', 'find',
        'list', 'get', 'tell', 'what', 'which', 'how'
    ]
}

# Common non-DFT queries to ignore
NON_DFT_PATTERNS = [
    # System commands
    r'^ls$', r'^pwd$', r'^cd$', r'^dir$', r'^echo', r'^cat', r'^grep', r'^rm', r'^cp', r'^mv',
    r'^mkdir', r'^rmdir', r'^touch', r'^chmod', r'^sudo', r'^apt', r'^pip', r'^conda',
    
    # Programming questions
    r'python', r'javascript', r'java', r'c\+\+', r'ruby', r'php', r'html', r'css',
    r'code', r'programming', r'function', r'variable', r'class', r'object',
    
    # General chat
    r'hello', r'hi', r'hey', r'how are you', r'what\'?s up', r'good morning',
    r'good afternoon', r'good evening', r'nice to meet', r'thanks', r'thank you',
    
    # Math (unless combined with DFT terms)
    r'calculate', r'solve', r'equation', r'formula', r'math',
    
    # Science (non-DFT)
    r'biology', r'chemistry (?!functional)', r'physics (?!quantum)', r'quantum (?!chemistry)',
    
    # Random
    r'weather', r'time', r'date', r'news', r'sports', r'movie', r'music', r'game',
    r'joke', r'story', r'help', r'who are you', r'what can you do'
]

def is_dft_query(text):
    """
    Strict check if query is DFT-related
    Returns (bool, reason)
    """
    if not text or len(text.strip()) == 0:
        return False, "empty query"
    
    original = text
    text = text.lower().strip()
    
    # Check for non-DFT patterns first
    for pattern in NON_DFT_PATTERNS:
        if re.search(pattern, text, re.IGNORECASE):
            return False, f"matched non-DFT pattern: {pattern}"
    
    # Split into words
    words = text.split()
    
    # Check for functional names (contain hyphens or all caps with length > 2)
    for word in words:
        clean_word = word.strip('.,?!;:()[]{}')
        if '-' in clean_word and not any(c.isdigit() for c in clean_word):  # Hyphenated but not numbers
            return True, "contains functional name with hyphen"
        if clean_word.isupper() and len(clean_word) > 2 and clean_word not in ['THE', 'AND', 'FOR', 'TOP']:
            return True, "contains uppercase functional name"
    
    # Check for property names (case insensitive)
    for prop in DFT_KEYWORDS['properties']:
        if prop in text:
            return True, f"contains property: {prop}"
    
    # Check for DFT terms
    for term in DFT_KEYWORDS['terms']:
        if term in text:
            return True, f"contains DFT term: {term}"
    
    # Check for functional names (partial)
    for func in DFT_KEYWORDS['functionals']:
        if func in text:
            return True, f"contains functional name: {func}"
    
    # Check for query patterns combined with DFT context
    has_query = any(q in text for q in DFT_KEYWORDS['queries'])
    if has_query:
        # If it has query words but no DFT terms, it's probably not DFT-related
        return False, "query words without DFT context"
    
    return False, "no DFT-related content found"

def question_to_sql(question):
    """Convert DFT question to SQL"""
    q = question.lower()
    
    # Property mapping
    properties = ['NCED', 'NCEC', 'NCD', 'IE', 'ID', 'TCE', 'TCD', 'BH', 'cx']
    
    # Find which property is being asked about
    asked_prop = None
    for prop in properties:
        if prop.lower() in q or prop in question:
            asked_prop = prop
            break
    
    # Extract functional names
    words = q.split()
    functionals = []
    for word in words:
        clean_word = word.strip('.,?!;:()[]{}')
        if '-' in clean_word and not any(c.isdigit() for c in clean_word):
            functionals.append(clean_word.upper())
        elif clean_word.isupper() and len(clean_word) > 2:
            # Check if it's a known functional
            conn = sqlite3.connect('dft.db')
            cursor = conn.cursor()
            cursor.execute("SELECT Functional FROM functionals WHERE Functional LIKE ?", (f'%{clean_word}%',))
            matches = cursor.fetchall()
            conn.close()
            if matches:
                functionals.append(clean_word)
    
    # Top/best query
    if any(word in q for word in ['top', 'best']):
        n = 5
        numbers = re.findall(r'\d+', q)
        if numbers:
            n = int(numbers[0])
        
        if asked_prop:
            return f"SELECT Functional, {asked_prop} FROM functionals ORDER BY {asked_prop} ASC LIMIT {n}"
        else:
            return "SELECT * FROM functionals ORDER BY NCED ASC LIMIT 5"
    
    # Comparison
    if any(word in q for word in ['compare', 'vs', 'versus']):
        if len(functionals) >= 2:
            func_list = "', '".join(functionals[:2])
            return f"SELECT * FROM functionals WHERE Functional IN ('{func_list}')"
        elif len(functionals) == 1:
            return f"SELECT * FROM functionals WHERE Functional = '{functionals[0]}'"
    
    # Single functional
    if functionals:
        return f"SELECT * FROM functionals WHERE Functional = '{functionals[0]}'"
    
    # Property-only query
    if asked_prop:
        return f"SELECT Functional, {asked_prop} FROM functionals ORDER BY {asked_prop} ASC LIMIT 5"
    
    # Default - show all functionals
    return "SELECT * FROM functionals ORDER BY Functional LIMIT 10"

def run_query(sql):
    """Execute SQL query"""
    try:
        conn = sqlite3.connect('dft.db')
        df = pd.read_sql_query(sql, conn)
        conn.close()
        return df, None
    except Exception as e:
        return None, str(e)

# Main app
def main():
    st.title("⚛️ DFT Functional Chat")
    st.caption("I only answer questions about DFT functionals and their rankings")
    
    # Initialize database
    if 'db_ready' not in st.session_state:
        df = init_db()
        st.session_state.db_ready = df is not None
        if df is not None:
            st.session_state.functionals = df['Functional'].tolist()
            st.session_state.properties = [c for c in df.columns if c not in ['Functional', 'Hybridization', 'Ingredients', 'Dispersion', 'cx']]
    
    # Check if data exists
    if not st.session_state.db_ready:
        st.error("❌ datatype_ranks.txt not found")
        st.stop()
    
    # Initialize chat history
    if "messages" not in st.session_state:
        st.session_state.messages = [
            {"role": "assistant", "content": "⚛️ I only answer questions about DFT functionals. Try:\n\n• Show top 5 for IE\n• Compare B3LYP and B3PW91\n• Best functional for BH\n• What's the NCED for B3LYP?"}
        ]
    
    # Display chat messages
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
            if "df" in message and message["df"] is not None:
                st.dataframe(message["df"], width='stretch')
    
    # Chat input
    if prompt := st.chat_input("Ask about DFT functionals only..."):
        # Add user message
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)
        
        # STRICT CHECK: Is this DFT-related?
        is_dft, reason = is_dft_query(prompt)
        
        if not is_dft:
            # Not DFT-related - polite ignore
            responses = [
                "⚛️ I specialize in DFT functionals only. Please ask about functional rankings or properties.",
                "🤖 I'm a DFT specialist. Try asking about IE, BH, or specific functionals like B3LYP.",
                "📊 I only know about DFT functional rankings. Ask me about properties like NCED or TCE.",
                "🧪 I'm here for DFT questions only. What would you like to know about functional performance?",
                "⚡ Please ask DFT-related questions about functional rankings or comparisons."
            ]
            import random
            response = random.choice(responses)
            
            with st.chat_message("assistant"):
                st.markdown(response)
            st.session_state.messages.append({"role": "assistant", "content": response})
            return
        
        # It's DFT-related - generate response
        with st.chat_message("assistant"):
            with st.spinner("🔍 Searching DFT database..."):
                # Convert to SQL
                sql = question_to_sql(prompt)
                
                # Run query
                df, error = run_query(sql)
                
                if error:
                    response = f"❌ Database error: {error}"
                    st.markdown(response)
                    st.session_state.messages.append({"role": "assistant", "content": response})
                    
                elif df is not None and not df.empty:
                    # Success response
                    if len(df) == 1:
                        response = f"✅ Found 1 result:"
                    else:
                        response = f"✅ Found {len(df)} results:"
                    
                    st.markdown(response)
                    st.dataframe(df, width='stretch')
                    
                    # Store in history
                    st.session_state.messages.append({
                        "role": "assistant", 
                        "content": response,
                        "df": df
                    })
                else:
                    response = "❌ No matching functionals found. Try a different query."
                    st.markdown(response)
                    st.session_state.messages.append({"role": "assistant", "content": response})

if __name__ == "__main__":
    main()
