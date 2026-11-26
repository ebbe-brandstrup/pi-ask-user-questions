import fcntl
import os
from pathlib import Path
import pty
import select
import signal
import struct
import subprocess
import tempfile
import termios
import time
import unittest


ROOT = Path(__file__).resolve().parents[1]
CTRL_C = b"\x03"
ENTER = b"\r"


class PiTerminal:
    def __init__(self, agent_dir):
        self.output = bytearray()
        self.fd, slave = pty.openpty()
        try:
            self.set_rows(20)
            self.process = subprocess.Popen(
                ["pi", "--offline", "--no-session", "--no-approve", "--no-extensions",
                 "--no-skills", "--no-context-files", "--no-mcp", "--tui-mode", "regular",
                 "--extension", str(ROOT / "index.ts"),
                 "--extension", str(ROOT / "tests/scripted-model.ts"),
                 "--model", "question-test/scripted", "--tools", "ask_user_question", "Open form"],
                cwd=agent_dir,
                env=dict(os.environ, PI_CODING_AGENT_DIR=agent_dir, TERM="xterm-256color"),
                stdin=slave, stdout=slave, stderr=slave, start_new_session=True,
            )
        except BaseException:
            os.close(self.fd)
            raise
        finally:
            os.close(slave)

    def close(self):
        self.process.kill()
        self.process.wait(timeout=5)
        os.close(self.fd)

    def set_rows(self, rows):
        fcntl.ioctl(self.fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, 96, 0, 0))

    def resize(self, rows):
        self.set_rows(rows)
        # The test opens the PTY without a controlling terminal, so deliver SIGWINCH explicitly.
        self.process.send_signal(signal.SIGWINCH)

    def send(self, keys):
        os.write(self.fd, keys)

    def expect(self, text, *, since=0):
        marker = text.encode()
        deadline = time.monotonic() + 8
        while self.output.find(marker, since) == -1:
            remaining = deadline - time.monotonic()
            if remaining <= 0 or not select.select([self.fd], [], [], remaining)[0]:
                break
            try:
                chunk = os.read(self.fd, 65536)
            except OSError:
                break
            if not chunk:
                break
            self.output.extend(chunk)
        if self.output.find(marker, since) == -1:
            tail = self.output[-3000:].decode(errors="replace")
            raise AssertionError(f"Pi did not render {text!r}. Terminal tail: {tail!r}")


class QuestionFormTest(unittest.TestCase):
    def setUp(self):
        agent_dir = self.enterContext(tempfile.TemporaryDirectory())
        self.pi = PiTerminal(agent_dir)
        self.addCleanup(self.pi.close)
        self.pi.expect("Esc cancel • ⋮")

    def test_growing_terminal_rows_reveals_options_without_navigation(self):
        self.assertNotIn(b"Option 16", self.pi.output)
        before_resize = len(self.pi.output)
        self.pi.resize(34)
        self.pi.expect("Option 16", since=before_resize)

    def test_one_ctrl_c_leaves_form_open_for_submission(self):
        self.pi.send(CTRL_C + ENTER)
        self.pi.expect("Test result: Choice: item-1")

    def test_two_ctrl_c_presses_cancel(self):
        self.pi.send(CTRL_C + CTRL_C)
        self.pi.expect("Test result: User cancelled the form")


if __name__ == "__main__":
    unittest.main()
