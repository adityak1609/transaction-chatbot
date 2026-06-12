FROM python:3.11-slim

# Set the working directory in the container
WORKDIR /app

# Copy the requirements file first to leverage Docker cache
COPY requirements.txt .

# Install dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy the rest of the application code
COPY . .

# Environment variable for Gemini API key (pass via docker run -e)
ENV GEMINI_API_KEY=""

# Expose the default Streamlit port
EXPOSE 8501

# Command to run the application
# We run db_setup.py first to ensure the database is seeded inside the container, then start Streamlit
CMD python db_setup.py && streamlit run app.py --server.address=0.0.0.0
