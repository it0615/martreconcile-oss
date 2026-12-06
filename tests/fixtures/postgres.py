"""Create and stop a task-owned PostgreSQL cluster with a private Unix socket."""

import json
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import psycopg2

ROLE = "mart_operator"
PORT = 5437


class Cluster:
    def __init__(self):
        self.temporary = TemporaryDirectory(prefix="mr-pg-", dir="/tmp")
        self.root = Path(self.temporary.name)
        self.socket = self.root / "socket"
        self.socket.mkdir(mode=0o700)
        self.data = self.root / "data"
        self.pg_ctl = shutil.which("pg_ctl")
        self.initdb = shutil.which("initdb")
        if not self.pg_ctl or not self.initdb:
            self.temporary.cleanup()
            raise RuntimeError("Local PostgreSQL initdb and pg_ctl are required")

    def __enter__(self):
        try:
            subprocess.run(
                [
                    self.initdb,
                    "-D",
                    self.data,
                    "-A",
                    "trust",
                    "-U",
                    ROLE,
                    "--no-locale",
                    "-E",
                    "UTF8",
                ],
                cwd=self.root,
                capture_output=True,
                check=True,
                timeout=25,
            )
            subprocess.run(
                [
                    self.pg_ctl,
                    "-D",
                    self.data,
                    "-l",
                    self.root / "postgres.log",
                    "-o",
                    (
                        f"-c listen_addresses='' -k {self.socket} -p {PORT} "
                        "-c unix_socket_permissions=0700"
                    ),
                    "-w",
                    "start",
                ],
                cwd=self.root,
                capture_output=True,
                check=True,
                timeout=25,
            )
        except BaseException:
            self.__exit__()
            raise
        return self

    def __exit__(self, *_):
        if (self.data / "postmaster.pid").exists():
            subprocess.run(
                [self.pg_ctl, "-D", self.data, "-m", "fast", "-w", "stop"],
                cwd=self.root,
                capture_output=True,
                check=True,
                timeout=25,
            )
        self.temporary.cleanup()

    def cli(self, schema, *arguments):
        return [
            sys.executable,
            "-I",
            "-m",
            "martreconcile",
            "--socket",
            self.socket,
            "--port",
            str(PORT),
            "--database",
            "postgres",
            "--user",
            ROLE,
            "--schema",
            schema,
            *arguments,
        ]

    def connect(self):
        return psycopg2.connect(
            host=str(self.socket),
            port=PORT,
            dbname="postgres",
            user=ROLE,
            password="",
            connect_timeout=5,
        )

    def call(self, schema, *arguments, expected=0):
        result = subprocess.run(
            self.cli(schema, *arguments),
            capture_output=True,
            check=False,
            timeout=90,
            cwd=self.root,
        )
        if result.returncode != expected:
            raise AssertionError((result.returncode, result.stderr.decode()))
        return json.loads(result.stdout if expected == 0 else result.stderr)
