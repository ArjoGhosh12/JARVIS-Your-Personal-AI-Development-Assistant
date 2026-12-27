from queue import Queue, Empty, Full


class EventBus:
    """Each message is a complete source snapshot. Never reconcile a partial queue entry."""
    def __init__(self, capacity=16):
        self.queue = Queue(capacity)

    def publish(self, source, findings, ttl):
        try:
            self.queue.put_nowait((source, tuple(findings), ttl))
            return True
        except Full:
            return False

    def drain(self, consume):
        for _ in range(self.queue.maxsize):
            try:
                item = self.queue.get_nowait()
            except Empty:
                break
            try:
                consume(*item)
            finally:
                self.queue.task_done()
