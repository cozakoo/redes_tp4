# Modulos del Cliente CFTP

El cliente está dividido en varios modulos para que cada uno sea reutilizable
y tu compañero pueda aprovechar partes del codigo sin necesidad de todo.

---

## Archivos

```
cliente.py                 - Punto de entrada (orquestacion principal)
cftp_protocolo.py         - Protocolo y funciones de red (REUTILIZABLE)
cftp_interfaz.py          - Interface de usuario con colores (REUTILIZABLE)
cftp_transferencias.py    - Gestion de archivos (REUTILIZABLE)
```

---

## cftp_protocolo.py

**Que hace:** Maneja toda la comunicacion TCP y el protocolo CFTP.

**Funciones principales:**

```python
conectar_servidor(ip, puerto)              # Conectarse al servidor
enviar_paquete(socket, tipo, datos)        # Enviar paquete CFTP
recibir_paquete_completo(socket)          # Recibir paquete completo
recibir_exacto(socket, cantidad)          # Recibir N bytes exactos

# Funciones para enviar cada tipo de mensaje
enviar_join(socket, usuario)
enviar_solicitud_lista(socket)
enviar_mensaje(socket, usuario_dest, texto)
enviar_solicitud_archivo(socket, usuario, nombre, tamanio)
enviar_respuesta_archivo(socket, id_trans, aceptado)
enviar_datos_archivo(socket, id_trans, fragmento)
enviar_abortar_archivo(socket, id_trans, razon)
```

**Como usar:**

```python
from cftp_protocolo import conectar_servidor, enviar_join, recibir_paquete_completo

# Conectar
socket = conectar_servidor("localhost", 8888)

# Registrarse
enviar_join(socket, "martin")

# Recibir datos
tipo_mensaje, payload = recibir_paquete_completo(socket)
```

---

## cftp_interfaz.py

**Que hace:** Maneja todo lo visual (colores, prompts, entrada del usuario).

**Clase:** `Interfaz`

```python
interfaz = Interfaz()

# Configurar
interfaz.establecer_usuario("martin")
interfaz.establecer_registrado(True)

# Mostrar mensajes
interfaz.mostrar_sistema("Mensaje del sistema (cian)")
interfaz.mostrar_chat("Mensaje publico (verde)")
interfaz.mostrar_privado("Mensaje privado (magenta)")
interfaz.mostrar_error("Error (rojo)")
interfaz.mostrar_advertencia("Advertencia (amarillo)")

# Leer entrada
entrada = interfaz.leer_entrada()
```

**Funciones helper:**

```python
formatear_tamanio(1024000)                 # -> "1000.00 KB"
generar_barra_progreso(512, 1024)         # -> ("[=====     ]", 50.0)
```

---

## cftp_transferencias.py

**Que hace:** Gestiona las descargas y subidas de archivos.

**Clase:** `GestorTransferencias`

```python
gestor = GestorTransferencias()

# Agregar una transferencia
gestor.agregar_transferencia(
    id_trans=1,
    tipo="descarga",
    nombre_archivo="documento.pdf",
    tamanio=1024000,
    usuario_remoto="juanito"
)

# Obtener info
info = gestor.obtener_transferencia(1)

# Actualizar progreso
gestor.actualizar_progreso(1, 512000)

# Listar todas activas
transferencias = gestor.listar_activas()

# Generar nombre unico (evita sobreescribir)
ruta = gestor.generar_nombre_unico("documento.pdf")
# Si existe -> "descargas/documento_1.pdf"
```

**Funciones para usar en threads:**

```python
# Subir un archivo (ejecutar en thread)
from cftp_transferencias import tarea_subida
t = threading.Thread(
    target=tarea_subida,
    args=(socket, 1, "archivo.txt", gestor, callback_error)
)
t.start()

# Procesar fragmento recibido
completada = procesar_fragmento_descarga(1, datos, gestor, callback_error)

# Abortar transferencia
abortar_transferencia(1, gestor)
```

---

## Como Reutilizar

### Opcion 1: Usar todo junto

```bash
python cliente.py localhost 8888
```

### Opcion 2: Tu compañero usa solo el protocolo

```python
from cftp_protocolo import conectar_servidor, enviar_join

socket = conectar_servidor("localhost", 8888)
enviar_join(socket, "nombre_usuario")
```

### Opcion 3: Tu compañero usa protocolo + interfaz

```python
from cftp_protocolo import conectar_servidor
from cftp_interfaz import Interfaz

interfaz = Interfaz()
socket = conectar_servidor("localhost", 8888)
interfaz.mostrar_sistema("Conectado!")
```

### Opcion 4: Tu compañero usa solo transferencias

```python
from cftp_transferencias import GestorTransferencias, tarea_subida

gestor = GestorTransferencias()
# ... resto del codigo
```

---

## Ejemplos Practicos

### Enviar un mensaje

```python
from cftp_protocolo import conectar_servidor, enviar_join, enviar_mensaje

socket = conectar_servidor("localhost", 8888)
enviar_join(socket, "alice")
enviar_mensaje(socket, "bob", "Hola Bob!")
```

### Subir un archivo

```python
from cftp_protocolo import enviar_solicitud_archivo
from cftp_transferencias import GestorTransferencias, tarea_subida
import threading

gestor = GestorTransferencias()

# Solicitar
enviar_solicitud_archivo(socket, "bob", "foto.jpg", 5000000)

# Cuando se acepte, subir
t = threading.Thread(
    target=tarea_subida,
    args=(socket, id_transferencia, "foto.jpg", gestor, error_callback)
)
t.start()
```

---

## Dependencias

Solo usa librerias standard de Python:
- `socket` - Comunicacion de red
- `struct` - Empaquetamiento binario
- `threading` - Threads/hilos
- `os` - Sistema de archivos
- `sys` - Sistema
- `time` - Tiempo

**Sin dependencias externas.** Tu compañero puede usarlo sin instalar nada.

---

## Notas Tecnicas

- Network Byte Order: Big Endian (usamos `struct.pack("!...")`)
- Tamanio de fragmento: 4096 bytes para archivos
- Thread-safe: GestorTransferencias usa locks
- Modular: Cada modulo puede usarse independiente

---

## Estructura de Datos

Cada transferencia activa se guarda como:

```python
{
    "tipo": "descarga" | "subida",
    "nombre": "archivo.pdf",
    "tamanio": 1024000,
    "transferido": 512000,
    "usuario": "nombre_otro_usuario",
    "ruta": "/ruta/local",
    "archivo": <archivo_abierto> | None
}
```

Esto facilita agregar features como barra de progreso, estimacion de tiempo, etc.
