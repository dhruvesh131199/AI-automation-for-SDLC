"""
Streamlit output handler for capturing and displaying console output in the UI.
"""

import sys
import io
import streamlit as st


class StreamlitStreamWriter:
    """
    A custom stream writer that captures output and sends it to Streamlit.
    Works like a file object but writes to Streamlit's UI.
    """
    
    def __init__(self, log_container, prefix=""):
        self.log_container = log_container
        self.buffer = ""
        self.prefix = prefix
    
    def write(self, message):
        """Capture print statements and write to Streamlit."""
        if message:
            self.buffer += message
            # Check if we have a complete line
            if '\n' in self.buffer:
                lines = self.buffer.split('\n')
                # Write all complete lines
                for line in lines[:-1]:
                    if line.strip():  # Only write non-empty lines
                        self._write_line(line)
                # Keep incomplete line in buffer
                self.buffer = lines[-1]
    
    def _write_line(self, line):
        """Write a single line to the log container."""
        if line:
            # Color code based on content
            if any(x in line.lower() for x in ['error', 'failed', '❌']):
                self.log_container.error(f"{self.prefix}{line}")
            elif any(x in line.lower() for x in ['success', 'completed', 'connected', '✅']):
                self.log_container.success(f"{self.prefix}{line}")
            elif any(x in line.lower() for x in ['warning', '⚠️']):
                self.log_container.warning(f"{self.prefix}{line}")
            else:
                self.log_container.write(f"{self.prefix}{line}")
    
    def flush(self):
        """Flush any remaining content in the buffer."""
        if self.buffer.strip():
            self._write_line(self.buffer)
            self.buffer = ""


class StreamlitOutputCapture:
    """
    Context manager to capture all print output and display in Streamlit.
    
    Usage:
        log_container = st.container()
        with StreamlitOutputCapture(log_container):
            # Any print statements here will show in Streamlit
            print("Hello from indexing!")
            run_indexing()
    """
    
    def __init__(self, log_container, prefix=""):
        self.log_container = log_container
        self.old_stdout = None
        self.old_stderr = None
        self.stream_writer = StreamlitStreamWriter(log_container, prefix)
    
    def __enter__(self):
        """Start capturing output."""
        self.old_stdout = sys.stdout
        self.old_stderr = sys.stderr
        sys.stdout = self.stream_writer
        sys.stderr = self.stream_writer
        return self
    
    def __exit__(self, *args):
        """Stop capturing output and restore original streams."""
        self.stream_writer.flush()
        sys.stdout = self.old_stdout
        sys.stderr = self.old_stderr
