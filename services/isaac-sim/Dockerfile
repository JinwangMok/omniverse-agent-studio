ARG ISAAC_SIM_IMAGE=nvcr.io/nvidia/isaac-sim:6.0.0-dev2
FROM ${ISAAC_SIM_IMAGE}

# Accept EULA non-interactively
ENV ACCEPT_EULA=Y \
    PRIVACY_CONSENT=Y

# Copy custom Kit extension
COPY kit-app/omni.studio.agent /isaac-sim/exts/omni.studio.agent

# Copy launch wrapper
COPY runheadless.webrtc.sh /isaac-sim/runheadless.webrtc.sh
RUN chmod +x /isaac-sim/runheadless.webrtc.sh

# Copy health check
COPY healthcheck.sh /healthcheck.sh
RUN chmod +x /healthcheck.sh

WORKDIR /isaac-sim

ENTRYPOINT ["/isaac-sim/runheadless.webrtc.sh"]
