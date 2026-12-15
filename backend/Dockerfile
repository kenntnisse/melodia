# Use an official Python runtime as a parent image
FROM python:3.9-slim

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# Create a non-root user and their home directory
RUN groupadd -r melodia && useradd -r -g melodia -m melodia

# Set the working directory
WORKDIR /app

# Give the user ownership of their home directory and the app dir
RUN chown -R melodia:melodia /home/melodia /app

# Switch to the non-root user
USER melodia

# Copy requirements first
COPY --chown=melodia:melodia requirements.txt .

# Install dependencies into the user's local directory
RUN pip install --no-cache-dir --user -r requirements.txt

# Add the user bin directory to PATH so commands are found
ENV PATH="/home/melodia/.local/bin:${PATH}"

# Copy the rest of the application code
COPY --chown=melodia:melodia . .

# Run the application
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
