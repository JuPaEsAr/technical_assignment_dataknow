FROM python:3.11-slim

WORKDIR /app

# Install Azure CLI so AzureCLICredential can call `az account get-access-token`
RUN apt-get update && apt-get install -y curl ca-certificates gnupg lsb-release && \
    curl -sL https://aka.ms/InstallAzureCLIDeb | bash && \
    apt-get clean && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

ENTRYPOINT ["python", "run.py"]
CMD ["--setup", "--trigger"]
