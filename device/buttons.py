"""4 botones → eventos: up, down, ok, back (+ up_hold/down_hold repetidos, ok_long, back_long).

Cada botón va de un GPIO (BCM) a GND; se usa la resistencia interna. En el simulador se meten eventos a mano."""
import queue


class Buttons:
    def __init__(self, pins, hold=0.6):
        self.q = queue.Queue()
        self._btns = []
        from gpiozero import Button
        for name, pin in pins.items():
            b = Button(pin, pull_up=True, bounce_time=0.04, hold_time=(0.35 if name in ("up", "down") else hold), hold_repeat=(name in ("up", "down")))
            held = {"v": False}

            def pressed(name=name, held=held):
                held["v"] = False

            def held_cb(name=name, held=held):
                held["v"] = True
                self.q.put(name + ("_hold" if name in ("up", "down") else "_long"))

            def released(name=name, held=held):
                if not held["v"]:
                    self.q.put(name)
                held["v"] = False

            b.when_pressed = pressed
            b.when_held = held_cb
            b.when_released = released
            self._btns.append(b)

    def get(self, timeout=None):
        try:
            return self.q.get(timeout=timeout)
        except queue.Empty:
            return None

    def drain(self):
        out = []
        while True:
            try:
                out.append(self.q.get_nowait())
            except queue.Empty:
                return out


class FakeButtons:
    """Cola de eventos manual (simulador y pruebas)."""
    def __init__(self):
        self.q = queue.Queue()

    def press(self, *names):
        for n in names:
            self.q.put(n)

    get = Buttons.get
    drain = Buttons.drain
