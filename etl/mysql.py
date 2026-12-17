"""One mysql.exe session owns the named lock and both transaction boundaries."""
import os
import subprocess
import tempfile
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

BIN = Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "MySQL/MySQL Server 8.4/bin"
LOGIN = ["--login-path=projectgroup14-etl", "--protocol=TCP", "--host=127.0.0.1",
         "--port=3306", "--user=pg14_etl"]


class Session:
    def __init__(self, process, errors):
        self.process = process
        self.errors = errors
        self.end = uuid4().hex.encode()
        self.streaming = False

    def fail(self):
        self.errors.seek(0)
        # Never echo an INSERT or a rejected data value into the report.
        for line in self.errors:
            if line.startswith(b"ERROR "):
                raise RuntimeError(line.decode(errors="replace").strip()[:300])
        raise RuntimeError("mysql exited unexpectedly")

    def rows(self, sql):
        """Stream tab-separated output. The pinned CSV has no tab, CR, LF or NUL."""
        self.streaming = True
        try:
            self.process.stdin.write(sql.encode() + b";\nSELECT '" + self.end + b"';\n")
            self.process.stdin.flush()
        except OSError:
            self.fail()
        for line in self.process.stdout:
            value = line.rstrip(b"\r\n")
            if value == self.end:
                self.streaming = False
                return
            yield value.decode("utf-8").split("\t")
        self.fail()

    def run(self, sql):
        return list(self.rows(sql))

    def scalar(self, sql):
        [[value]] = self.run(sql)
        return int(value)


@contextmanager
def connect(options=LOGIN, bin_dir=BIN):
    if options == LOGIN:
        entry = subprocess.check_output([str(bin_dir / "mysql_config_editor.exe"), "print",
                                         "--login-path=projectgroup14-etl"])
        if b"[projectgroup14-etl]" not in entry.splitlines():
            raise RuntimeError("Missing login-path projectgroup14-etl. See docs/P06.md.")
    args = [str(bin_dir / "mysql.exe"), "--no-defaults", *options, "--connect-timeout=5",
            "--batch", "--raw", "--silent", "--quick", "--unbuffered", "--skip-column-names",
            "--default-character-set=utf8mb4", "--local-infile=0", "--skip-reconnect"]
    with tempfile.TemporaryFile() as errors:
        with subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=errors,
                              bufsize=1024 * 1024) as proc:
            session = Session(proc, errors)
            try:
                yield session
            finally:
                # EOF lets mysql close normally and release the lock on failure too.
                try:
                    if proc.poll() is None:
                        proc.stdin.close()
                        # A failed comparison may leave a large SELECT unread. Drain it
                        # so the client can send COM_QUIT instead of stranding a lock.
                        if session.streaming:
                            while proc.stdout.read(1024 * 1024):
                                pass
                        proc.wait(timeout=15)
                finally:
                    if proc.poll() is None:
                        proc.kill()
                        proc.wait(timeout=15)
