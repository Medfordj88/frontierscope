FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    QT_QPA_PLATFORM=offscreen \
    HOME=/tmp/frontierscope

RUN apt-get update && apt-get install -y --no-install-recommends \
    fonts-dejavu-core libatomic1 libdbus-1-3 libegl1 libfontconfig1 libgl1 \
    libglib2.0-0 libstdc++6 libwayland-client0 libwayland-cursor0 libwayland-egl1 \
    libxkbcommon0 xkb-data \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /workspace
COPY requirements.txt requirements-docker.txt ./
RUN python -m pip install --no-cache-dir --only-binary=:all: -r requirements-docker.txt
COPY *.py *.svg *.html ./
USER 1000:1000
RUN python -c "from app import application; app = application()"
CMD ["python", "-m", "unittest", "-v"]
