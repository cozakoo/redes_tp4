# Modulos del Cliente CFTP

El cliente está dividido en módulos reutilizables para facilitar la integración con otros proyectos.

---

## Estructura

```
client/
├── client.py                # Punto de entrada (orquestacion)
├── cftp_protocol.py        # Protocolo y red (REUTILIZABLE)
├── cftp_ui.py              # Interface de usuario (REUTILIZABLE)
├── cftp_transfers.py       # Gestion de transferencias (REUTILIZABLE)
├── cftp_commands.py        # Procesamiento de comandos
└── README.md
```

---

## Modulo: cftp_protocol.py

**Proposito:** Manejar el protocolo CFTP a nivel de transporte.

**Funciones principales:**

```python
send_packet(sock, type_code, payload)        # Enviar paquete CFTP
recv_packet(sock)                            # Recibir paquete CFTP
recv_exact(sock, length)                     # Recibir N bytes exactos
connect_server(ip, port)                     # Conectar a servidor

# Funciones helper para cada tipo de mensaje
send_join(sock, username)
send_list_request(sock)
send_message(sock, dest_username, text)
send_file_request(sock, dest_username, filename, filesize)
send_file_response(sock, transfer_id, accepted)
send_file_data(sock, transfer_id, chunk)
send_file_abort(sock, transfer_id, reason)
send_ping(sock)
```

**Constantes:**

```python
TYPE_JOIN, TYPE_MSG, TYPE_FILE_REQ, ...  # Tipos de mensaje
MAX_NICKNAME, MAX_MESSAGE, FILE_CHUNK_SIZE
```

**Como usar:**

```python
from cftp_protocol import connect_server, send_join, recv_packet

sock = connect_server("localhost", 8888)
send_join(sock, "usuario")
type_code, payload = recv_packet(sock)
```

---

## Modulo: cftp_ui.py

**Proposito:** Manejar interface de usuario (colores, input/output).

**Clase principal:** `UIHandler`

```python
ui = UIHandler()
ui.set_username("ariel")
ui.set_registered(True)

# Imprimir mensajes con color
ui.print_system(msg)      # Cyan
ui.print_chat(msg)        # Verde
ui.print_private(msg)     # Magenta
ui.print_error(msg)       # Rojo
ui.print_warn(msg)        # Amarillo
ui.print_file(msg)        # Amarillo (transferencias)

# Lectura de entrada
user_input = ui.read_input()
```

**Funciones helper:**

```python
format_size(bytes)                  # Convertir bytes a KB/MB
format_progress_bar(current, total) # Generar barra de progreso
```

**Como reemplazar:** Heredar de `UIHandler` e implementar los metodos `print_*`

---

## Modulo: cftp_transfers.py

**Proposito:** Gestionar transferencias de archivos (upload/download).

**Clase principal:** `TransferManager`

```python
transfer_mgr = TransferManager(download_dir="download")

# Registrar transferencia
transfer_mgr.add_transfer(
    transfer_id=1,
    transfer_type="download",
    filename="archivo.pdf",
    filesize=1024000,
    peer="usuario_remoto"
)

# Obtener informacion
info = transfer_mgr.get_transfer(1)

# Actualizar progreso
transfer_mgr.update_progress(1, 512000)

# Obtener listado activo
transfers = transfer_mgr.list_active()

# Remover transferencia
transfer_mgr.remove_transfer(1)

# Generar nombre unico
filepath = transfer_mgr.get_unique_filename("documento.pdf")
# Resultado: "download/documento.pdf" o "download/documento_1.pdf"
```

**Funciones worker (ejecutar en threads):**

```python
upload_worker(sock, transfer_id, filepath, transfer_mgr, on_error_callback)
download_worker(sock, transfer_id, transfer_info, transfer_mgr, on_error_callback)
handle_file_data_chunk(transfer_id, chunk, transfer_mgr, on_error_callback)
abort_transfer(transfer_id, transfer_mgr)
```

---

## Modulo: cftp_commands.py

**Proposito:** Procesar comandos del usuario (/list, /msg, /send, etc).

**Clase principal:** `CommandHandler`

```python
cmd_handler = CommandHandler(sock, username, ui, transfer_mgr)

# Procesar entrada del usuario
continue_loop = cmd_handler.process_command(user_input)
# Retorna False si usuario escribio /quit, True para continuar
```

---

## Como Reutilizar en Otro Proyecto

### Opcion 1: Usar como cliente completo

```bash
python client/client.py localhost 8888
```

### Opcion 2: Importar solo protocolo

```python
from cftp_protocol import connect_server, send_join, recv_packet

sock = connect_server("server_ip", 8888)
send_join(sock, "mi_usuario")

while True:
    type_code, payload = recv_packet(sock)
    # Procesar segun type_code
```

### Opcion 3: Importar protocolo + UI

```python
from cftp_protocol import connect_server
from cftp_ui import UIHandler

ui = UIHandler()
sock = connect_server("localhost", 8888)
ui.print_system("Conectado al servidor")
```

### Opcion 4: Importar solo transferencias

```python
from cftp_transfers import TransferManager, upload_worker
import threading

transfer_mgr = TransferManager()

# Iniciar upload en thread
t = threading.Thread(
    target=upload_worker,
    args=(sock, transfer_id, filepath, transfer_mgr, error_callback)
)
t.start()
```

---

## Ejemplos Rapidos

### Conectar y enviar mensaje

```python
from cftp_protocol import connect_server, send_join, send_message

sock = connect_server("localhost", 8888)
send_join(sock, "alice")
send_message(sock, "bob", "Hola Bob!")
```

### Transferir archivo

```python
from cftp_protocol import send_file_request
from cftp_transfers import upload_worker, TransferManager
import threading

transfer_mgr = TransferManager()
send_file_request(sock, "bob", "documento.pdf", 1024000)

# Cuando se acepte...
t = threading.Thread(
    target=upload_worker,
    args=(sock, transfer_id, "documento.pdf", transfer_mgr, lambda tid, msg: print(msg))
)
t.start()
```

---

## Dependencias

Cada modulo solo depende de librerias standard de Python:
- `socket` - Red
- `struct` - Empaquetamiento binario
- `threading` - Hilos
- `os` - Sistema de archivos
- `sys` - Sistema
- `time` - Temporizacion

No hay dependencias externas.

---

## Extensiones Posibles

Para tu compañero:

1. **Reemplazar UI:** Crear clase que herede de `UIHandler`
2. **Agregar autenticacion:** Extender `cftp_protocol.py` con funciones auth
3. **Agregar compresion:** Modificar `cftp_transfers.py` para comprimir
4. **Agregar persistencia:** Extender `TransferManager` para guardar en BD
5. **Agregar GUI:** Reemplazar `UIHandler` por interfaz grafica

---

## Notas Tecnicas

- Network Byte Order: Big Endian (usamos `struct.pack("!...")`)
- Chunk size: 4096 bytes para transferencias de archivo
- Thread-safe: TransferManager usa locks para acceso seguro
- Modular: Cada modulo es independiente (bajo acoplamiento)
