FROM python:3.11-slim@sha256:7032841967d07aa3353905945dc186901c89b6b319c61425f4439f677a4a8a34 AS build
WORKDIR /build
COPY requirements.lock pyproject.toml MANIFEST.in README.md LICENSE ./
COPY src/ src/
RUN python -m pip wheel --no-cache-dir --only-binary=:all: --no-binary=dbt-core-experimental-parser --require-hashes --wheel-dir /wheels -r requirements.lock
RUN python -m pip wheel --no-deps --no-cache-dir --wheel-dir /wheels .

FROM python:3.11-slim@sha256:7032841967d07aa3353905945dc186901c89b6b319c61425f4439f677a4a8a34
COPY --from=build /wheels/ /wheels/
RUN --network=none python -m pip install --no-index --no-deps --no-cache-dir /wheels/*.whl     && rm -r /wheels
ENV PYTHONDONTWRITEBYTECODE=1 DBT_SEND_ANONYMOUS_USAGE_STATS=false TMPDIR=/state
WORKDIR /state
USER 65534:65534
ENTRYPOINT ["martreconcile"]
CMD ["--help"]
