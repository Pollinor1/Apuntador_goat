"""WiFi y Bluetooth: se apagan del todo al APUNTAR (para gastar menos batería) y se encienden al SINCRONIZAR.

Se usa  rfkill  (apagado por software). Si el programa se para o arranca, el servicio vuelve a encender el WiFi
(ver install/apuntador.service), así nunca te quedas sin poder entrar por SSH al reiniciar."""
import os
import subprocess
import time


def _run(cmd, t=15):
    try:
        subprocess.run(cmd, capture_output=True, timeout=t)
    except Exception:
        pass


class Radio:
    def __init__(self, cfg, run=_run):
        self.run = run
        # solo toca el WiFi en una Raspberry de verdad (no en el simulador ni en los tests)
        self.real = os.path.isdir("/sys/class/net/wlan0") and not cfg.get("display", {}).get("sim")
        self.wifi_on = True

    def _cmd(self, c):
        if self.real:
            self.run(c)

    def wifi(self, on):
        if on:
            self._cmd(["rfkill", "unblock", "wifi"])
            self._cmd(["nmcli", "radio", "wifi", "on"])
        else:
            self._cmd(["rfkill", "block", "wifi"])
        self.wifi_on = bool(on)

    def apuntar(self):
        """Modo APUNTAR: WiFi y Bluetooth apagados."""
        self.wifi(False)
        self._cmd(["rfkill", "block", "bluetooth"])

    def restaurar(self):
        """Antes de apagar o reiniciar: deja el WiFi encendido para que el próximo arranque lo tenga."""
        self.wifi(True)

    @staticmethod
    def conectado():
        """¿Hay ruta por defecto por wlan0? (WiFi asociado y con IP)"""
        try:
            for ln in open("/proc/net/route").read().splitlines()[1:]:
                f = ln.split()
                if f[0].startswith("wlan") and f[1] == "00000000":
                    return True
        except OSError:
            pass
        return False

    def esperar(self, timeout=45, stop=lambda: False):
        """Espera a que el WiFi tenga conexión. True si la hay."""
        if not self.real:
            return True
        end = time.time() + timeout
        while time.time() < end and not stop():
            if self.conectado():
                return True
            time.sleep(1)
        return self.conectado()
