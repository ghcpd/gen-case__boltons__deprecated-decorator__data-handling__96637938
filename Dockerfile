# Auto-generated — installs runtime + test dependencies
FROM python:3.8-slim

# OS-level tooling needed by many Python packages
RUN apt-get update && apt-get install -y --no-install-recommends \
        git curl build-essential && \
    rm -rf /var/lib/apt/lists/*

WORKDIR /repo
COPY . /repo

# Ensure pip + pytest are available
RUN python3 -m pip install --upgrade pip setuptools wheel && \
    python3 -m pip install pytest>=7.0

# Base package install (editable)
RUN python3 -m pip install -e . 2>/dev/null \
    || SETUPTOOLS_SCM_PRETEND_VERSION=0.0.0 python3 -m pip install -e . 2>/dev/null \
    || python3 -m pip install . 2>/dev/null \
    || SETUPTOOLS_SCM_PRETEND_VERSION=0.0.0 python3 -m pip install . 2>/dev/null \
    || true

# Strategy 1a: common extras (no optional-dependency groups detected)
RUN python3 -m pip install -e ".[test]" 2>/dev/null \
    || SETUPTOOLS_SCM_PRETEND_VERSION=0.0.0 python3 -m pip install -e ".[test]" 2>/dev/null \
    || true
RUN python3 -m pip install -e ".[testing]" 2>/dev/null \
    || SETUPTOOLS_SCM_PRETEND_VERSION=0.0.0 python3 -m pip install -e ".[testing]" 2>/dev/null \
    || true
RUN python3 -m pip install -e ".[tests]" 2>/dev/null \
    || SETUPTOOLS_SCM_PRETEND_VERSION=0.0.0 python3 -m pip install -e ".[tests]" 2>/dev/null \
    || true
RUN python3 -m pip install -e ".[dev]" 2>/dev/null \
    || SETUPTOOLS_SCM_PRETEND_VERSION=0.0.0 python3 -m pip install -e ".[dev]" 2>/dev/null \
    || true
RUN python3 -m pip install -e ".[all]" 2>/dev/null \
    || SETUPTOOLS_SCM_PRETEND_VERSION=0.0.0 python3 -m pip install -e ".[all]" 2>/dev/null \
    || true
RUN python3 -m pip install -e ".[async]" 2>/dev/null \
    || SETUPTOOLS_SCM_PRETEND_VERSION=0.0.0 python3 -m pip install -e ".[async]" 2>/dev/null \
    || true

# Strategy 2: requirements files
RUN python3 -m pip install -r "requirements-test.txt" 2>/dev/null || true

# Editable install (no deps) — import resolves to /repo source
RUN python3 -m pip install -e . --no-deps 2>/dev/null \
    || SETUPTOOLS_SCM_PRETEND_VERSION=0.0.0 python3 -m pip install -e . --no-deps 2>/dev/null \
    || true

CMD ["python3"]
