"""Sample buffering, recording and trigger timing, independent of menu input."""
import threading
import time
from collections import deque

import numpy as np


class SampleBuffer:
    """Read on a worker thread; take() waits for samples or reports a timeout/error.

    A bounded queue prevents memory growth. Reading pauses when it is full.
    Start lazily, so a short replay is not consumed during the countdown.
    """

    def __init__(self, source, capacity=250):
        self.source = source
        self.capacity = capacity
        self.queue = deque()
        self.condition = threading.Condition()
        self.stopped = threading.Event()
        self.error = None
        self.finished = False
        self.thread = None

    def _read(self):
        stream = self.source.read_samples()
        try:
            for sample in stream:
                with self.condition:
                    self.condition.wait_for(lambda: len(self.queue) < self.capacity or self.stopped.is_set())
                    if self.stopped.is_set():
                        break
                    self.queue.append(sample)
                    self.condition.notify_all()
        except Exception as exc:
            self.error = exc
        finally:
            stream.close()
            with self.condition:
                self.finished = True
                self.condition.notify_all()

    def clear(self):
        with self.condition:
            self.queue.clear()
            self.condition.notify_all()

    def take(self, n, timeout=5):
        if n < 1:
            raise ValueError("n must be positive")
        if self.thread is None:
            self.thread = threading.Thread(target=self._read, daemon=True)
            self.thread.start()
        deadline = time.monotonic() + timeout
        samples = []
        with self.condition:
            while len(samples) < n:
                if self.queue:
                    samples.append(self.queue.popleft())
                    self.condition.notify_all()
                elif self.finished:
                    if self.error:
                        raise RuntimeError(f"Sample source failed: {self.error}") from self.error
                    raise EOFError("Sample source ended before enough samples arrived")
                else:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        raise TimeoutError("No complete clip arrived; check the glove connection")
                    self.condition.wait(remaining)
        return samples

    def close(self):
        self.stopped.set()
        if hasattr(self.source, "close"):
            self.source.close()
        with self.condition:
            self.condition.notify_all()
        if self.thread:
            self.thread.join(timeout=2)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


def countdown():
    for number in (3, 2, 1):
        print(number, flush=True)
        time.sleep(1)
    print("GO!", flush=True)


def record_clip(source, name, countdown_fn=countdown):
    if hasattr(source, "set_gesture"):
        source.set_gesture(name)
    print(f"Record {name}: hold/do the gesture for 2 seconds")
    countdown_fn()
    with SampleBuffer(source) as buffer:
        buffer.clear()
        samples = buffer.take(100, timeout=6)
    return np.stack([sample.values for sample in samples])


class Debouncer:
    """Fire once per held gesture after 3 agreements; rearm on change/rejection.

    Every firing also starts a 1.5-second quiet period, including for other names.
    """

    def __init__(self, consecutive=3, refractory=1.5, clock=time.monotonic):
        self.consecutive, self.refractory, self.clock = consecutive, refractory, clock
        self.name, self.count, self.fired = None, 0, False
        self.last_fire = float("-inf")

    def update(self, gesture):
        if gesture != self.name or gesture is None:
            self.name, self.count, self.fired = gesture, 0, False
        if gesture is None or self.fired:
            return None
        if self.clock() - self.last_fire < self.refractory:
            self.count = 0
            return None
        self.count += 1
        if self.count < self.consecutive:
            return None
        self.last_fire, self.fired = self.clock(), True
        return gesture
