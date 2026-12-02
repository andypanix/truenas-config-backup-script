FROM python:3.11-slim

# Set the working directory
WORKDIR /app

# Required to install dependencies from git URLs in requirements.txt
RUN apt-get update \
	&& apt-get install -y --no-install-recommends git \
	&& rm -rf /var/lib/apt/lists/*

# Copy the requirements.txt file and install the dependencies
COPY requirements.txt requirements.txt
RUN pip3 install --no-cache-dir -r requirements.txt

# Copy the script file and set the CMD instruction
COPY truenas-backup.py .
CMD ["python3", "truenas-backup.py"]
