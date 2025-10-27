# Use a modern, slim Python image
FROM python:3.11-slim

# Set environment variables for Python
ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

# Set the working directory inside the container
WORKDIR /app

# Install netcat (for our wait-for-it script) and other essentials
RUN apt-get update && \
    apt-get install -y netcat-openbsd curl && \
    rm -rf /var/lib/apt/lists/*

# Copy only the requirements file first to leverage Docker cache
COPY requirements.txt .

# Install Python dependencies
RUN pip install --upgrade pip && \
    pip install -r requirements.txt

# Copy the rest of the application code
COPY ./app ./app
COPY ./scripts ./scripts

# Create the uploads directory
RUN mkdir -p /app/uploads

# Expose the port the app will run on
EXPOSE 8000