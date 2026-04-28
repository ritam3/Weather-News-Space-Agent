# Start from a small Python 3.11 base image for the CrewAI backend.
FROM python:3.11-slim

# Prevent Python from writing .pyc files and force unbuffered logs in containers.
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# Create a dedicated non-root user for safer container execution.
RUN useradd --create-home --shell /usr/sbin/nologin appuser

# Set the working directory for the application code.
WORKDIR /app

# Copy dependency metadata first so Docker can reuse this layer when only code changes.
COPY requirements.txt .

# Install Python dependencies before copying the rest of the source tree.
RUN pip install --no-cache-dir -r requirements.txt

# Copy the backend application code into the image.
COPY app ./app

# Adjust file ownership so the non-root user can read the application files.
RUN chown -R appuser:appuser /app

# Drop privileges before running the application process.
USER appuser

# Document the port exposed by the FastAPI backend service.
EXPOSE 8000

# Launch the backend FastAPI application.
CMD ["python", "-m", "app.main"]
