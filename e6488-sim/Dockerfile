# ELEN E6488 simulation image (Fall 2026)
#   ASTRA-sim (analytical and optional ns-3 backends) + Chakra, Calculon, SST 16.0.0 (core + elements),
#   and the group's optical circuit switch element (reconfig.matching_switch) for SST.
#
# Build:  docker build -t e6488-sim .            (about 30-60 min on a laptop; JOBS sets build parallelism)
# Run:    docker run --rm -it -v "$PWD/work:/work" e6488-sim
FROM ubuntu:22.04

ARG JOBS=2
ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential gcc g++ make cmake git wget ca-certificates \
        autoconf automake libtool libtool-bin libltdl-dev \
        python3 python3-dev python3-pip python3-venv \
        libboost-dev libboost-program-options-dev \
        openmpi-bin libopenmpi-dev zlib1g-dev graphviz \
        vim nano less procps time \
    && rm -rf /var/lib/apt/lists/*

# Python tools live in one virtual environment (Chakra, Calculon, plotting).
RUN python3 -m venv /opt/venv && /opt/venv/bin/pip install --no-cache-dir --upgrade pip
ENV PATH=/opt/venv/bin:$PATH
RUN pip install --no-cache-dir numpy sympy graphviz pandas pydot matplotlib

# ---------------------------------------------------------------- abseil + protobuf (as in ASTRA-sim's own Dockerfile)
ARG ABSL_VER=20240722.0
RUN cd /tmp && wget -q https://github.com/abseil/abseil-cpp/releases/download/${ABSL_VER}/abseil-cpp-${ABSL_VER}.tar.gz \
    && tar -xf abseil-cpp-${ABSL_VER}.tar.gz && mkdir abseil-cpp-${ABSL_VER}/build && cd abseil-cpp-${ABSL_VER}/build \
    && cmake .. -DCMAKE_CXX_STANDARD=14 -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX=/opt/absl \
    && cmake --build . --target install --config Release --parallel ${JOBS} \
    && rm -rf /tmp/abseil-cpp-*
ENV absl_DIR=/opt/absl

ARG PROTOBUF_VER=29.0
RUN cd /tmp && wget -q https://github.com/protocolbuffers/protobuf/releases/download/v${PROTOBUF_VER}/protobuf-${PROTOBUF_VER}.tar.gz \
    && tar -xf protobuf-${PROTOBUF_VER}.tar.gz && mkdir protobuf-${PROTOBUF_VER}/build && cd protobuf-${PROTOBUF_VER}/build \
    && cmake .. -DCMAKE_CXX_STANDARD=14 -DCMAKE_BUILD_TYPE=Release -Dprotobuf_BUILD_TESTS=OFF \
         -Dprotobuf_ABSL_PROVIDER=package -DCMAKE_INSTALL_PREFIX=/opt/protobuf \
    && cmake --build . --target install --config Release --parallel ${JOBS} \
    && rm -rf /tmp/protobuf-*
ENV PATH=/opt/protobuf/bin:$PATH \
    protobuf_DIR=/opt/protobuf \
    PROTOBUF_FROM_SOURCE=True
RUN pip install --no-cache-dir protobuf==5.${PROTOBUF_VER}

# ---------------------------------------------------------------- ASTRA-sim (analytical backends + optional ns-3) + Chakra
ARG ASTRA_SIM_COMMIT=4ce9ecfe746a3ee5fe47559a11d91644d641fa7f
ARG ENABLE_ASTRA_NS3=0
RUN git clone https://github.com/astra-sim/astra-sim.git /opt/astra-sim \
    && cd /opt/astra-sim && git checkout ${ASTRA_SIM_COMMIT} \
    && git submodule update --init --recursive \
         extern/graph_frontend/chakra extern/network_backend/analytical \
         extern/remote_memory_backend/analytical extern/helper/fmt extern/helper/spdlog \
    && python3 -c 'import sys; from pathlib import Path; p=Path(sys.argv[1]); s=p.read_text(); old="  NUM_THREADS=$(nproc)"; assert old in s, "Unexpected ASTRA analytical build script"; p.write_text(s.replace(old, f"  NUM_THREADS={sys.argv[2]}", 1))' \
         build/astra_analytical/build.sh "${JOBS}" \
    && ./build/astra_analytical/build.sh \
    && pip install --no-cache-dir ./extern/graph_frontend/chakra \
    && (cd extern/graph_frontend/chakra/schema/protobuf \
        && /opt/protobuf/bin/protoc --version \
        && /opt/protobuf/bin/protoc --proto_path=. --python_out=. et_def.proto) \
    && cp extern/graph_frontend/chakra/schema/protobuf/et_def_pb2.py \
         "$(python -c 'import site; print(site.getsitepackages()[0] + "/chakra/schema/protobuf/et_def_pb2.py")')" \
    && python -c "from chakra.schema.protobuf import et_def_pb2" \
    && if [ "${ENABLE_ASTRA_NS3}" = "1" ]; then \
         git submodule update --init --recursive extern/network_backend/ns-3 \
         && python3 -c 'import sys; from pathlib import Path; p=Path(sys.argv[1]); s=p.read_text(); old="./ns3 build AstraSimNetwork -j $(nproc)"; assert old in s, "Unexpected ASTRA ns-3 build script"; p.write_text(s.replace(old, f"./ns3 build AstraSimNetwork -j {sys.argv[2]}"))' \
              build/astra_ns3/build.sh "${JOBS}" \
         && ./build/astra_ns3/build.sh; \
       fi
ENV ASTRA_SIM=/opt/astra-sim \
    ASTRA_NS3_BIN=/opt/astra-sim/extern/network_backend/ns-3/build/scratch/ns3.42-AstraSimNetwork-default \
    PATH=/opt/astra-sim/build/astra_analytical/build/bin:/opt/astra-sim/extern/network_backend/ns-3/build/scratch:$PATH

# ---------------------------------------------------------------- Calculon
ARG CALCULON_COMMIT=caa4b11f8fe1fee3ba57adaacb7590d7deabd053
RUN git clone https://github.com/calculon-ai/calculon.git /opt/calculon \
    && cd /opt/calculon && git checkout ${CALCULON_COMMIT} \
    && pip install --no-cache-dir -e .
ENV CALCULON=/opt/calculon

# ---------------------------------------------------------------- SST 16.0.0 core + elements
ARG SST_VER=16.0.0
RUN cd /tmp && wget -q https://github.com/sstsimulator/sst-core/releases/download/v${SST_VER}_Final/sstcore-${SST_VER}.tar.gz \
    && tar -xf sstcore-${SST_VER}.tar.gz && cd "$(tar -tzf sstcore-${SST_VER}.tar.gz | head -1 | cut -d/ -f1)" \
    && ./configure --prefix=/opt/sst/core --disable-mpi --with-python=/usr/bin/python3-config \
    && make -j${JOBS} && make install \
    && (find /opt/sst/core -type f \( -name '*.so' -o -perm -u+x \) -exec strip --strip-debug {} + 2>/dev/null || true) \
    && cd /tmp && rm -rf /tmp/sstcore-* /tmp/sst-core*
ENV PATH=/opt/sst/core/bin:$PATH \
    SST_CORE_HOME=/opt/sst/core
RUN cd /tmp && wget -q https://github.com/sstsimulator/sst-elements/releases/download/v${SST_VER}_Final/sstelements-${SST_VER}.tar.gz \
    && tar -xf sstelements-${SST_VER}.tar.gz && cd "$(tar -tzf sstelements-${SST_VER}.tar.gz | head -1 | cut -d/ -f1)" \
    && ./configure --prefix=/opt/sst/elements --with-sst-core=/opt/sst/core \
    && make -j${JOBS} && make install \
    && (find /opt/sst/elements -type f \( -name '*.so' -o -perm -u+x \) -exec strip --strip-debug {} + 2>/dev/null || true) \
    && cd /tmp && rm -rf /tmp/sstelements-* /tmp/sst-elements*
ENV SST_ELEMENTS_HOME=/opt/sst/elements
# SST also loads element libraries from /work/sst-lib, where `make install` puts a student's library,
# so components built in /work load in every new container without being registered.
ENV SST_LIB_PATH=/work/sst-lib

# ---------------------------------------------------------------- group OCS element + starters
COPY ocs-element /opt/e6488/ocs-element
RUN cd /opt/e6488/ocs-element && make -j${JOBS} \
    && sst-register reconfig reconfig_LIBDIR=/opt/e6488/ocs-element && make clean-objects
COPY starters /opt/e6488/starters
COPY README.md /opt/e6488/README.md

ARG IMAGE_SOURCE=""
LABEL org.opencontainers.image.source="${IMAGE_SOURCE}" \
      org.opencontainers.image.title="e6488-sim" \
      org.opencontainers.image.description="ELEN E6488 Fall 2026: ASTRA-sim, Calculon, SST 16.0.0 + OCS element" \
      e6488.astra-sim.commit="${ASTRA_SIM_COMMIT}" e6488.calculon.commit="${CALCULON_COMMIT}" e6488.sst.version="${SST_VER}"

WORKDIR /work
CMD ["/bin/bash"]
