FROM debian:bookworm-slim

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
    PATH="/opt/venv/bin:${PATH}" \
    JUNIT_CONSOLE_JAR=/opt/sandbox-jars/junit/junit-platform-console-standalone-1.11.4.jar \
    JACOCO_AGENT_JAR=/opt/sandbox-jars/jacoco/org.jacoco.agent-0.8.12-runtime.jar \
    JACOCO_CLI_JAR=/opt/sandbox-jars/jacoco/org.jacoco.cli-0.8.12-nodeps.jar \
    PIT_JARS_DIR=/opt/sandbox-jars/pit

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        ca-certificates \
        curl \
        openjdk-17-jdk-headless \
        python3 \
        python3-pip \
        python3-venv \
    && rm -rf /var/lib/apt/lists/* \
    && python3 -m venv /opt/venv

RUN pip install --no-cache-dir \
    "fastapi==0.165.2" \
    "uvicorn[standard]==0.56.0" \
    "pydantic==2.14.4"

# Download JUnit Console, JaCoCo, and PIT CLI jars at build time with SHA-256 verification.
RUN mkdir -p /opt/sandbox-jars/junit /opt/sandbox-jars/jacoco /opt/sandbox-jars/pit \
    && curl -fsSL -o /opt/sandbox-jars/junit/junit-platform-console-standalone-1.11.4.jar \
        "https://repo1.maven.org/maven2/org/junit/platform/junit-platform-console-standalone/1.11.4/junit-platform-console-standalone-1.11.4.jar" \
    && curl -fsSL -o /opt/sandbox-jars/jacoco/org.jacoco.agent-0.8.12-runtime.jar \
        "https://repo1.maven.org/maven2/org/jacoco/org.jacoco.agent/0.8.12/org.jacoco.agent-0.8.12-runtime.jar" \
    && curl -fsSL -o /opt/sandbox-jars/jacoco/org.jacoco.cli-0.8.12-nodeps.jar \
        "https://repo1.maven.org/maven2/org/jacoco/org.jacoco.cli/0.8.12/org.jacoco.cli-0.8.12-nodeps.jar" \
    && curl -fsSL -o /opt/sandbox-jars/pit/pitest-command-line-1.17.1.jar \
        "https://repo1.maven.org/maven2/org/pitest/pitest-command-line/1.17.1/pitest-command-line-1.17.1.jar" \
    && curl -fsSL -o /opt/sandbox-jars/pit/pitest-entry-1.17.1.jar \
        "https://repo1.maven.org/maven2/org/pitest/pitest-entry/1.17.1/pitest-entry-1.17.1.jar" \
    && curl -fsSL -o /opt/sandbox-jars/pit/pitest-1.17.1.jar \
        "https://repo1.maven.org/maven2/org/pitest/pitest/1.17.1/pitest-1.17.1.jar" \
    && curl -fsSL -o /opt/sandbox-jars/pit/pitest-html-report-1.17.1.jar \
        "https://repo1.maven.org/maven2/org/pitest/pitest-html-report/1.17.1/pitest-html-report-1.17.1.jar" \
    && curl -fsSL -o /opt/sandbox-jars/pit/pitest-junit5-plugin-1.2.1.jar \
        "https://repo1.maven.org/maven2/org/pitest/pitest-junit5-plugin/1.2.1/pitest-junit5-plugin-1.2.1.jar" \
    && curl -fsSL -o /opt/sandbox-jars/pit/jopt-simple-4.9.jar \
        "https://repo1.maven.org/maven2/net/sf/jopt-simple/jopt-simple/4.9/jopt-simple-4.9.jar" \
    && curl -fsSL -o /opt/sandbox-jars/pit/asm-9.7.1.jar \
        "https://repo1.maven.org/maven2/org/ow2/asm/asm/9.7.1/asm-9.7.1.jar" \
    && curl -fsSL -o /opt/sandbox-jars/pit/asm-commons-9.7.1.jar \
        "https://repo1.maven.org/maven2/org/ow2/asm/asm-commons/9.7.1/asm-commons-9.7.1.jar" \
    && curl -fsSL -o /opt/sandbox-jars/pit/asm-tree-9.7.1.jar \
        "https://repo1.maven.org/maven2/org/ow2/asm/asm-tree/9.7.1/asm-tree-9.7.1.jar" \
    && curl -fsSL -o /opt/sandbox-jars/pit/asm-analysis-9.7.1.jar \
        "https://repo1.maven.org/maven2/org/ow2/asm/asm-analysis/9.7.1/asm-analysis-9.7.1.jar" \
    && curl -fsSL -o /opt/sandbox-jars/pit/asm-util-9.7.1.jar \
        "https://repo1.maven.org/maven2/org/ow2/asm/asm-util/9.7.1/asm-util-9.7.1.jar" \
    && curl -fsSL -o /opt/sandbox-jars/pit/commons-text-1.12.0.jar \
        "https://repo1.maven.org/maven2/org/apache/commons/commons-text/1.12.0/commons-text-1.12.0.jar" \
    && curl -fsSL -o /opt/sandbox-jars/pit/commons-lang3-3.14.0.jar \
        "https://repo1.maven.org/maven2/org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.jar" \
    && curl -fsSL -o /opt/sandbox-jars/pit/stringtemplate-3.2.1.jar \
        "https://repo1.maven.org/maven2/org/antlr/stringtemplate/3.2.1/stringtemplate-3.2.1.jar" \
    && curl -fsSL -o /opt/sandbox-jars/pit/antlr-2.7.7.jar \
        "https://repo1.maven.org/maven2/antlr/antlr/2.7.7/antlr-2.7.7.jar" \
    && printf "%s\n" \
        "b016ef6b1c3454d6d7c2c88ce081dabf289699686af6622d6e4e2e1b54b4a2fc  /opt/sandbox-jars/junit/junit-platform-console-standalone-1.11.4.jar" \
        "115e8e6e6593ca3a9892dfef695df4d487c706e59e71e64dc0ab95716ee02622  /opt/sandbox-jars/jacoco/org.jacoco.agent-0.8.12-runtime.jar" \
        "594c01125b84864a7fc5a9efab19b71b7de36b27346863f6d7cd0cd45400ceb0  /opt/sandbox-jars/jacoco/org.jacoco.cli-0.8.12-nodeps.jar" \
        "61b26262dbacd8ef7c3c25ff1a767c346d914a50e0c49c3ca5ee718cfe99858b  /opt/sandbox-jars/pit/pitest-command-line-1.17.1.jar" \
        "e4d0551b7c6c0a51e454b5e3f25081f0e3ef1941455be9b7790855954c0e6ed2  /opt/sandbox-jars/pit/pitest-entry-1.17.1.jar" \
        "a82a2a04c222252962d8cc0bb75a9fab514d83099d3654163f9a8d34b9707e22  /opt/sandbox-jars/pit/pitest-1.17.1.jar" \
        "0637147b5244a47669d135093bb134892a3ddbfac8db4dafc93fedb90824045c  /opt/sandbox-jars/pit/pitest-html-report-1.17.1.jar" \
        "9d944887a583ebd4adc33d2d26b8b56639fd53fee93b4d068a90596705c072b5  /opt/sandbox-jars/pit/pitest-junit5-plugin-1.2.1.jar" \
        "26c5856e954b5f864db76f13b86919b59c6eecf9fd930b96baa8884626baf2f5  /opt/sandbox-jars/pit/jopt-simple-4.9.jar" \
        "8cadd43ac5eb6d09de05faecca38b917a040bb9139c7edeb4cc81c740b713281  /opt/sandbox-jars/pit/asm-9.7.1.jar" \
        "9a579b54d292ad9be171d4313fd4739c635592c2b5ac3a459bbd1049cddec6a0  /opt/sandbox-jars/pit/asm-commons-9.7.1.jar" \
        "9929881f59eb6b840e86d54570c77b59ce721d104e6dfd7a40978991c2d3b41f  /opt/sandbox-jars/pit/asm-tree-9.7.1.jar" \
        "85b29371884ba31bb76edf22323c2c24e172c3267a67152eba3d1ccc2e041ef2  /opt/sandbox-jars/pit/asm-analysis-9.7.1.jar" \
        "f885be71b5c90556f5f1ad1c4f9276b29b96057c497d46666fe4ddbec3cb43c6  /opt/sandbox-jars/pit/asm-util-9.7.1.jar" \
        "de023257ff166044a56bd1aa9124e843cd05dac5806cc705a9311f3556d5a15f  /opt/sandbox-jars/pit/commons-text-1.12.0.jar" \
        "7b96bf3ee68949abb5bc465559ac270e0551596fa34523fddf890ec418dde13c  /opt/sandbox-jars/pit/commons-lang3-3.14.0.jar" \
        "f66ce72e965e5301cb0f020e54d2ba6ad76feb91b3cbfc30dbbf00c06a6df6d7  /opt/sandbox-jars/pit/stringtemplate-3.2.1.jar" \
        "88fbda4b912596b9f56e8e12e580cc954bacfb51776ecfddd3e18fc1cf56dc4c  /opt/sandbox-jars/pit/antlr-2.7.7.jar" \
        | sha256sum -c -

RUN groupadd --system sandbox \
    && useradd --system --gid sandbox --create-home --home-dir /home/sandbox sandbox

WORKDIR /app

COPY --chown=sandbox:sandbox backend/core/contracts.py /app/backend/core/contracts.py
COPY --chown=sandbox:sandbox backend/sandboxes/clock_pinning.py /app/backend/sandboxes/clock_pinning.py
COPY --chown=sandbox:sandbox backend/sandboxes/java_jacoco/runner.py /app/backend/sandboxes/java_jacoco/runner.py

RUN chown -R sandbox:sandbox /app /opt/venv /opt/sandbox-jars

EXPOSE 9002

USER sandbox

CMD ["uvicorn", "backend.sandboxes.java_jacoco.runner:app", "--host", "0.0.0.0", "--port", "9002"]
