"""RTOS-style helpers, reused from our LAB4 (lab4.py): same names as FreeRTOS."""
import threading
import time


def task_create(func, name):
    """xTaskCreate(): run func forever in its own thread."""
    t = threading.Thread(target=func, name=name, daemon=True)
    t.start()
    return t


def task_delay(ms):
    """vTaskDelay(): block this task only."""
    time.sleep(ms / 1000)


class BinarySemaphore:
    """xSemaphoreCreateBinary(): the value is either 0 or 1."""

    def __init__(self):
        self._cond = threading.Condition()
        self._available = False          # created empty, like FreeRTOS

    def give(self):
        """xSemaphoreGive(): returns False if it was already given."""
        with self._cond:
            if self._available:
                return False
            self._available = True
            self._cond.notify()
            return True

    def take(self, timeout=None):
        """xSemaphoreTake(): wait until given (or timeout in seconds)."""
        with self._cond:
            ok = self._cond.wait_for(lambda: self._available, timeout)
            if ok:
                self._available = False
            return ok
