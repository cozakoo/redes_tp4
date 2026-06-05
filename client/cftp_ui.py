"""
CFTP UI - Interface de usuario

Modulo para manejo de entrada/salida con colores ANSI.
Puede ser reutilizado o reemplazado por otra interfaz.
"""

import sys

# Colores ANSI
COLOR_RESET = "\033[0m"
COLOR_BOLD = "\033[1m"
COLOR_SYSTEM = "\033[36m"      # Cian
COLOR_PRIVATE = "\033[35m"     # Magenta
COLOR_CHAT = "\033[32m"        # Verde
COLOR_ERROR = "\033[31m"       # Rojo
COLOR_WARN = "\033[33m"        # Amarillo


class UIHandler:
    """Manejador de interfaz de usuario"""

    def __init__(self):
        self.username = ""
        self.registered = False

    def set_username(self, username):
        """Configurar nombre de usuario actual"""
        self.username = username

    def set_registered(self, registered):
        """Actualizar estado de registro"""
        self.registered = registered

    def print_message(self, msg, color=COLOR_RESET):
        """
        Imprimir mensaje limpio con refresco de prompt.

        Args:
            msg: Mensaje a mostrar
            color: Color ANSI para el mensaje
        """
        sys.stdout.write(f"\r\033[K{color}{msg}{COLOR_RESET}\n")
        self._print_prompt()

    def print_system(self, msg):
        """Imprimir mensaje del sistema"""
        self.print_message(msg, COLOR_SYSTEM)

    def print_chat(self, msg):
        """Imprimir mensaje de chat publico"""
        self.print_message(msg, COLOR_CHAT)

    def print_private(self, msg):
        """Imprimir mensaje privado"""
        self.print_message(msg, COLOR_PRIVATE)

    def print_error(self, msg):
        """Imprimir mensaje de error"""
        self.print_message(msg, COLOR_ERROR)

    def print_warn(self, msg):
        """Imprimir advertencia"""
        self.print_message(msg, COLOR_WARN)

    def print_file(self, msg):
        """Imprimir mensaje de transferencia de archivo"""
        self.print_message(msg, COLOR_WARN)

    def _print_prompt(self):
        """Imprimir prompt actual"""
        if self.registered:
            prompt = f"{COLOR_BOLD}[{self.username}] > {COLOR_RESET}"
        else:
            prompt = f"{COLOR_BOLD}[Invitado] > {COLOR_RESET}"
        sys.stdout.write(prompt)
        sys.stdout.flush()

    def read_input(self):
        """
        Leer entrada del usuario.

        Returns:
            String con entrada, o None si EOF
        """
        try:
            return input()
        except (KeyboardInterrupt, EOFError):
            return None


def format_size(size_bytes):
    """
    Convertir bytes a formato legible (B, KB, MB).

    Args:
        size_bytes: Cantidad de bytes

    Returns:
        String formateado
    """
    if size_bytes < 1024:
        return f"{size_bytes} B"
    elif size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.2f} KB"
    else:
        return f"{size_bytes / (1024 * 1024):.2f} MB"


def format_progress_bar(current, total, width=10):
    """
    Generar barra de progreso simple.

    Args:
        current: Bytes transferidos
        total: Total de bytes
        width: Ancho de la barra

    Returns:
        Tupla (barra_string, porcentaje)
    """
    if total == 0:
        percent = 0
    else:
        percent = (current / total) * 100

    filled = int(percent // 10)
    bar = "[" + "=" * filled + " " * (width - filled) + "]"

    return bar, percent
