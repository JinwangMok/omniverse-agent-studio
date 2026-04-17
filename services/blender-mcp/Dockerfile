FROM ubuntu:22.04

ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y \
    wget xz-utils python3 python3-pip python3-venv \
    libxi6 libxxf86vm1 libxfixes3 libxrender1 \
    libgl1-mesa-glx libglu1-mesa libsm6 libxext6 \
    && rm -rf /var/lib/apt/lists/*

ENV BLENDER_VERSION=4.2.10
RUN wget -q https://download.blender.org/release/Blender4.2/blender-${BLENDER_VERSION}-linux-x64.tar.xz \
    && tar -xf blender-${BLENDER_VERSION}-linux-x64.tar.xz -C /opt/ \
    && rm blender-${BLENDER_VERSION}-linux-x64.tar.xz \
    && ln -s /opt/blender-${BLENDER_VERSION}-linux-x64/blender /usr/local/bin/blender

WORKDIR /app
COPY pyproject.toml ./
COPY src/ ./src/

RUN pip3 install --no-cache-dir -e .

ENV BLENDER_BIN=blender
ENV BLENDER_BRIDGE_HOST=127.0.0.1
ENV BLENDER_BRIDGE_PORT=9876
ENV BLENDER_MCP_PORT=8002
ENV BLENDER_MCP_AUTOSTART=1

EXPOSE 8002

CMD ["blender-mcp"]
