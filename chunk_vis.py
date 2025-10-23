# chunk_viz_tool.py

import streamlit as st
import json
import sqlite3
import pandas as pd
from pathlib import Path
from typing import Dict, List, Any, Optional
import tempfile
import os

class ChunkVisualizer:
    
    def __init__(self):
        self.chunks_data = []
        self.source_type = None
        
    def load_from_sqlite(self, db_path: str, table_name: str = "chunks"):

        try:
            conn = sqlite3.connect(db_path)
            query = f"SELECT * FROM {table_name}"
            df = pd.read_sql_query(query, conn)
            conn.close()
            
            self.chunks_data = df.to_dict('records')
            self.source_type = "SQLite"
            return True
        except Exception as e:
            st.error(f"Error loading from SQLite: {str(e)}")
            return False
    
    def load_from_json(self, json_path: str):

        try: 
            with open(json_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            # Handle different JSON structures
            if isinstance(data, list):
                self.chunks_data = data
            elif isinstance(data, dict) and 'chunks' in data:
                self.chunks_data = data['chunks']
            else:
                self.chunks_data = [data]
                
            self.source_type = "JSON"
            return True
        except Exception as e:
            st.error(f"Error loading from JSON: {str(e)}")
            return False
    
    def get_chunk_count(self) -> int:
        return len(self.chunks_data)
    
    def get_chunk_fields(self) -> List[str]:
        if not self.chunks_data:
            return []
        
        fields = set()
        for chunk in self.chunks_data:
            fields.update(chunk.keys())
        return sorted(list(fields))
    
    def search_chunks(self, query: str, field: str = "all") -> List[Dict]:
   
        if not self.chunks_data:
            return []
        
        results = []
        query_lower = query.lower()
        
        for chunk in self.chunks_data:
            if field == "all":
                # Search all string fields
                for key, value in chunk.items():
                    if isinstance(value, str) and query_lower in value.lower():
                        results.append(chunk)
                        break
            else:
                # Search specific field
                if field in chunk and isinstance(chunk[field], str):
                    if query_lower in chunk[field].lower():
                        results.append(chunk)
        
        return results
    
    def filter_by_field_value(self, field: str, value: str) -> List[Dict]:
        
        if not self.chunks_data:
            return []
        
        return [chunk for chunk in self.chunks_data 
                if field in chunk and str(chunk[field]) == value]

def setup_streamlit_app():
    
    st.set_page_config(
        page_title="Chunk Visualization Tool",
        page_icon="🔍",
        layout="wide",
        initial_sidebar_state="expanded"
    )
    
    st.title("🔍 Chunk Visualization Tool")
    st.markdown("""
    This tool helps visualize and debug ingested chunks from SQLite databases or JSON files.
    Use it to inspect chunk structure, search content, and analyze patterns.
    """)
    
    # initialize session state
    if 'viz' not in st.session_state:
        st.session_state.viz = ChunkVisualizer()
    if 'search_results' not in st.session_state:
        
        st.session_state.search_results = None

def sidebar_controls():
    
    st.sidebar.header("Data Source")
    
    source_type = st.sidebar.radio(
        "Select Source Type:",
        ["SQLite", "JSON"]
    )
    
    if source_type == "SQLite":
        db_file = st.sidebar.file_uploader(
            "Upload SQLite Database", 
            type=['db', 'sqlite'],
            help="Upload your SQLite database file"
        )
        table_name = st.sidebar.text_input("Table Name", value="chunks")
        
        if db_file and table_name:
            if st.sidebar.button("Load from SQLite"):
                with tempfile.NamedTemporaryFile(delete=False, suffix='.db') as tmp_file:
                    tmp_file.write(db_file.getvalue())
                    tmp_path = tmp_file.name
                
                success = st.session_state.viz.load_from_sqlite(tmp_path, table_name)
                os.unlink(tmp_path)
                
                if success:
                    st.sidebar.success(f"Loaded {st.session_state.viz.get_chunk_count()} chunks")
                    st.session_state.search_results = None
    
    else:  # json
        json_file = st.sidebar.file_uploader(
            "Upload JSON File", 
            type=['json'],
            help="Upload your JSON chunks file"
        )
        
        if json_file and st.sidebar.button("Load from JSON"):
            with tempfile.NamedTemporaryFile(delete=False, suffix='.json') as tmp_file:
                tmp_file.write(json_file.getvalue())
                tmp_path = tmp_file.name
            
            success = st.session_state.viz.load_from_json(tmp_path)
            os.unlink(tmp_path)
            
            if success:
                st.sidebar.success(f"Loaded {st.session_state.viz.get_chunk_count()} chunks")
                st.session_state.search_results = None
    
    # Display basic info if data is loaded
    if st.session_state.viz.chunks_data:
        st.sidebar.header("Dataset Info")
        st.sidebar.write(f"**Total Chunks:** {st.session_state.viz.get_chunk_count()}")
        st.sidebar.write(f"**Source:** {st.session_state.viz.source_type}")
        
        fields = st.session_state.viz.get_chunk_fields()
        st.sidebar.write(f"**Fields ({len(fields)}):**")
        for field in fields:
            st.sidebar.write(f"• {field}")

def search_interface():
    
    if not st.session_state.viz.chunks_data:
        st.info("Please load a dataset using the sidebar controls.")
        return
    
    st.header("Search & Filter")
    
    col1, col2 = st.columns([2, 1])
    
    with col1:
        search_query = st.text_input(
            "Search Text",
            placeholder="Enter text to search across chunks..."
        )
    
    with col2:
        search_field = st.selectbox(
            "Search Field",
            ["all"] + st.session_state.viz.get_chunk_fields()
        )
    
    col3, col4 = st.columns(2)
    
    with col3:
        if st.button("Search", type="primary"):
            if search_query:
                results = st.session_state.viz.search_chunks(search_query, search_field)
                st.session_state.search_results = results
                st.success(f"Found {len(results)} matching chunks")
            else:
                st.warning("Please enter a search query")
    
    with col4:
        if st.button("Clear Search"):
            st.session_state.search_results = None
            st.rerun()
    
    # Field-based filtering
    st.subheader("Filter by Field Value")
    filter_col1, filter_col2, filter_col3 = st.columns(3)
    
    with filter_col1:
        filter_field = st.selectbox(
            "Field to Filter",
            [""] + st.session_state.viz.get_chunk_fields()
        )
    
    with filter_col2:
        if filter_field:
            # Get unique values for the selected field
            values = set()
            for chunk in st.session_state.viz.chunks_data:
                if filter_field in chunk:
                    values.add(str(chunk[filter_field]))
            filter_value = st.selectbox("Value", [""] + sorted(list(values)))
    
    with filter_col3:
        if filter_field and filter_value and st.button("Apply Filter"):
            results = st.session_state.viz.filter_by_field_value(filter_field, filter_value)
            st.session_state.search_results = results
            st.success(f"Found {len(results)} chunks with {filter_field} = {filter_value}")

def display_chunks():
    
    if not st.session_state.viz.chunks_data:
        return
    
    # Determine which data to display
    if st.session_state.search_results is not None:
        display_data = st.session_state.search_results
        display_title = f"Search Results ({len(display_data)} chunks)"
    else:
        display_data = st.session_state.viz.chunks_data
        display_title = f"All Chunks ({len(display_data)} chunks)"
    
    st.header(display_title)
    
    if not display_data:
        st.warning("No chunks match your search criteria.")
        return
    
    # Chunk navigation
    chunk_count = len(display_data)
    chunks_per_page = st.selectbox("Chunks per page", [5, 10, 25, 50], index=1)
    
    if 'page_number' not in st.session_state:
        st.session_state.page_number = 0
    
    total_pages = max(1, (chunk_count - 1) // chunks_per_page + 1)
    
    col1, col2, col3 = st.columns([1, 2, 1])
    with col1:
        if st.button("Previous") and st.session_state.page_number > 0:
            st.session_state.page_number -= 1
    with col2:
        st.write(f"Page {st.session_state.page_number + 1} of {total_pages}")
    with col3:
        if st.button("Next") and st.session_state.page_number < total_pages - 1:
            st.session_state.page_number += 1
    
    # Display chunks for current page
    start_idx = st.session_state.page_number * chunks_per_page
    end_idx = min(start_idx + chunks_per_page, chunk_count)
    
    for i in range(start_idx, end_idx):
        chunk = display_data[i]
        
        with st.expander(f"Chunk {i + 1} (Index {i})", expanded=(i == start_idx)):
            
            # Display in tabs for better organization
            tab1, tab2 = st.tabs(["Formatted View", "Raw JSON"])
            
            with tab1:
                # Display common fields in a structured way
                if 'id' in chunk:
                    st.write(f"**ID:** {chunk['id']}")
                if 'content' in chunk:
                    st.write("**Content:**")
                    st.text_area("", chunk['content'], height=150, key=f"content_{i}", label_visibility="collapsed")
                if 'metadata' in chunk and isinstance(chunk['metadata'], dict):
                    st.write("**Metadata:**")
                    for key, value in chunk['metadata'].items():
                        st.write(f"  - **{key}:** {value}")
                
                # Display all fields
                st.write("**All Fields:**")
                for key, value in chunk.items():
                    if key not in ['content', 'metadata']:
                        if isinstance(value, str) and len(value) > 200:
                            st.write(f"**{key}:**")
                            st.text_area("", value, height=100, key=f"{key}_{i}", label_visibility="collapsed")
                        else:
                            st.write(f"**{key}:** {value}")
            
            with tab2:
                st.json(chunk, expanded=False)

def analytics_view():
    
    if not st.session_state.viz.chunks_data:
        return
    
    st.header("Analytics & Insights")
    
    data = st.session_state.viz.chunks_data
    
    # Basic statistics
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric("Total Chunks", len(data))
    
    with col2:
        # Calculate average content length
        content_lengths = [len(chunk.get('content', '')) for chunk in data]
        avg_length = sum(content_lengths) / len(content_lengths) if content_lengths else 0
        st.metric("Avg Content Length", f"{avg_length:.0f} chars")
    
    with col3:
        # Count chunks with metadata
        chunks_with_metadata = sum(1 for chunk in data if chunk.get('metadata'))
        st.metric("With Metadata", chunks_with_metadata)
    
    with col4:
        # Unique fields count
        fields = st.session_state.viz.get_chunk_fields()
        st.metric("Unique Fields", len(fields))
    
    # Field distribution
    st.subheader("Field Distribution")
    field_counts = {}
    for chunk in data:
        for field in chunk.keys():
            field_counts[field] = field_counts.get(field, 0) + 1
    
    field_df = pd.DataFrame({
        'Field': list(field_counts.keys()),
        'Count': list(field_counts.values()),
        'Percentage': [count/len(data)*100 for count in field_counts.values()]
    }).sort_values('Count', ascending=False)
    
    st.dataframe(field_df,width='stretch')

def main():
    
    setup_streamlit_app() 
    sidebar_controls()
    
    if st.session_state.viz.chunks_data:
        tab1, tab2 = st.tabs(["Chunk Browser", "Analytics"])
        
        with tab1:
            search_interface()
            display_chunks()
        
        with tab2:
            analytics_view()
    else:
        st.info("👈 Please upload a SQLite database or JSON file to get started.")

if __name__ == "__main__":
    main()