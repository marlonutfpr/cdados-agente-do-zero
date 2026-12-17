# Imagem do assistente de vendas. Uso com o docker compose: veja a seção Docker do README.
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    MPLBACKEND=Agg \
    MPLCONFIGDIR=/tmp/matplotlib \
    HOME=/tmp

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

# O código também é montado como volume pelo compose, então as edições feitas
# no seu editor valem na hora, sem reconstruir a imagem.
COPY . .

CMD ["python", "agente.py"]
