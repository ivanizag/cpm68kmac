FROM debian:bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends \
      g++ make python3 cpmtools hfsutils unzip ca-certificates \
    && rm -rf /var/lib/apt/lists/*
# m68: runs CP/M-68K .68K binaries (DRI AS68/LO68/C) directly on Linux
COPY third_party/m68 /opt/m68
RUN cd /opt/m68 && g++ -DNDEBUG -DM68 -O3 -fno-builtin -I . m68.cxx m68000.cxx -o /usr/local/bin/m68
WORKDIR /work
