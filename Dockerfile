# Base image includes Chromium + all system dependencies pre-installed.
FROM mcr.microsoft.com/playwright/python:v1.60.0-jammy

WORKDIR /app

# Copy and install Python dependencies first — maximises layer cache reuse
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Ensure the Playwright browser matches the pip-installed version
RUN playwright install chromium

# Copy application source
COPY . .

# Create runtime directories the app writes to
RUN mkdir -p tmp allure-results

# Streamlit default port
EXPOSE 8501

HEALTHCHECK --interval=30s --timeout=10s --start-period=10s --retries=3 \
    CMD curl -f http://localhost:8501/_stcore/health || exit 1

CMD ["streamlit", "run", "app.py", \
     "--server.port=8501", \
     "--server.address=0.0.0.0", \
     "--server.headless=true"]