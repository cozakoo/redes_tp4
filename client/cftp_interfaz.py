"""
Interfaz de Usuario - Manejo de entrada/salida con colores

Modulo para imprimir mensajes con colores ANSI y leer del usuario.
Se puede reemplazar por otra interfaz (GUI, web, etc).
"""

import sys

# Codigos ANSI para colores en terminal
COLOR_RESET = "\033[0m"
COLOR_NEGRITA = "\033[1m"
COLOR_SISTEMA = "\033[36m"      # Cian
COLOR_PRIVADO = "\033[35m"      # Magenta
COLOR_CHAT = "\033[32m"         # Verde
COLOR_ERROR = "\033[31m"        # Rojo
COLOR_ADVERTENCIA = "\033[33m"  # Amarillo


class Interfaz:
    """Maneja toda la interface de usuario del cliente"""

    def __init__(self):
        self.usuario = ""
        self.registrado = False

    def establecer_usuario(self, usuario):
        """Guarda el nombre de usuario actual"""
        self.usuario = usuario

    def establecer_registrado(self, estado):
        """Actualiza si el usuario esta registrado o no"""
        self.registrado = estado

    def mostrar_mensaje(self, texto, color=COLOR_RESET):
        """
        Muestra un mensaje y redibuja el prompt.

        Limpia la linea actual y vuelve a mostrar el prompt
        para que el usuario siga escribiendo.

        Args:
            texto: Mensaje a mostrar
            color: Codigo de color ANSI
        """
        # Limpiar linea actual y mostrar mensaje
        sys.stdout.write(f"\r\033[K{color}{texto}{COLOR_RESET}\n")
        self._mostrar_prompt()

    def mostrar_sistema(self, texto):
        """Mostrar mensaje del sistema (cian)"""
        self.mostrar_mensaje(texto, COLOR_SISTEMA)

    def mostrar_chat(self, texto):
        """Mostrar mensaje publico del chat (verde)"""
        self.mostrar_mensaje(texto, COLOR_CHAT)

    def mostrar_privado(self, texto):
        """Mostrar mensaje privado (magenta)"""
        self.mostrar_mensaje(texto, COLOR_PRIVADO)

    def mostrar_error(self, texto):
        """Mostrar mensaje de error (rojo)"""
        self.mostrar_mensaje(texto, COLOR_ERROR)

    def mostrar_advertencia(self, texto):
        """Mostrar advertencia (amarillo)"""
        self.mostrar_mensaje(texto, COLOR_ADVERTENCIA)

    def mostrar_archivo(self, texto):
        """Mostrar mensaje de transferencia (amarillo)"""
        self.mostrar_mensaje(texto, COLOR_ADVERTENCIA)

    def _mostrar_prompt(self):
        """Redibuja el prompt para que siga escribiendo el usuario"""
        if self.registrado:
            prompt = f"{COLOR_NEGRITA}[{self.usuario}] > {COLOR_RESET}"
        else:
            prompt = f"{COLOR_NEGRITA}[Invitado] > {COLOR_RESET}"
        sys.stdout.write(prompt)
        sys.stdout.flush()

    def leer_entrada(self):
        """
        Lee una linea de entrada del usuario.

        Returns:
            String ingresado, o None si se presiono Ctrl+C o EOF
        """
        try:
            return input()
        except (KeyboardInterrupt, EOFError):
            return None


def formatear_tamanio(bytes_cantidad):
    """
    Convierte bytes a formato legible (B, KB, MB).

    Ej: 1024 -> "1.00 KB"
    Ej: 1048576 -> "1.00 MB"
    """
    if bytes_cantidad < 1024:
        return f"{bytes_cantidad} B"
    elif bytes_cantidad < 1024 * 1024:
        return f"{bytes_cantidad / 1024:.2f} KB"
    else:
        return f"{bytes_cantidad / (1024 * 1024):.2f} MB"


def generar_barra_progreso(actual, total, ancho=10):
    """
    Genera una barra de progreso visual simple.

    Ej: [=====     ] 50%

    Args:
        actual: Bytes transferidos hasta ahora
        total: Total de bytes a transferir
        ancho: Ancho de la barra en caracteres

    Returns:
        Tupla (string_barra, porcentaje)
    """
    if total == 0:
        porcentaje = 0
    else:
        porcentaje = (actual / total) * 100

    rellenos = int(porcentaje // 10)
    barra = "[" + "=" * rellenos + " " * (ancho - rellenos) + "]"

    return barra, porcentaje
