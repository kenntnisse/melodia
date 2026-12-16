# Use an official Python runtime as a parent image
FROM python:3.12-slim

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# Create a non-root user and their home directory
RUN groupadd -r melodia && useradd -r -g melodia -m melodia

# Set the working directory
WORKDIR /app

# Copy requirements first and install as root (before switching to melodia user)
COPY --chown=root:root requirements.txt .

# Install dependencies as root so they go to site-packages, not .local/
RUN pip install --no-cache-dir -r requirements.txt

# Give the melodia user ownership of /app
RUN chown -R melodia:melodia /app

# Switch to the non-root user
USER melodia

# Copy the rest of the application code
COPY --chown=melodia:melodia . .

# Run the application using python -m uvicorn
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8001"]
