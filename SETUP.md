# Guia de Instalacion - CFTP

---

## Requisitos

- Docker Desktop (para ejecutar con Docker)
- Python 3.6 o superior
- GCC (para compilar servidor sin Docker)

---

## Paso 1: Instalacion de Requisitos

Descargar e instalar:
- Docker Desktop
- Python 3.6+

Al instalar Python, marcar "Add Python to PATH".

Verificar instalacion:
```bash
python --version
docker --version
```

---

## Paso 2: Preparar el Proyecto

Abre PowerShell o CMD en la carpeta del proyecto.

---

## Opcion 1: Con Docker (Recomendado)

Terminal 1 - Iniciar servidor:
```bash
docker-compose up --build
```

Espera a ver: `[INFO] Servidor CFTP corriendo en el puerto 8888...`

Terminal 2 - Iniciar primer cliente:
```bash
python client/cliente.py localhost 8888
```

Se te pedira ingresar userName:
```
Ingresa tu usuario para unirte al chat: ariel
```

Terminal 3 - Iniciar segundo cliente:
```bash
python client/cliente.py localhost 8888
```

Ingresa otro userName (ej: martin).

El servidor soporta multiples clientes conectados simultaneamente. El limite practico depende de los recursos disponibles, pero tipicamente puede manejar decenas de conexiones concurrentes sin problemas.

---

## Opcion 2: Sin Docker (Compilacion Local)

Terminal 1 - Compilar y ejecutar servidor:
```bash
cd server
make
./server 8888
```

Espera a ver: `[INFO] Servidor CFTP corriendo en el puerto 8888...`

Terminal 2 - Ejecutar cliente:
```bash
python client/client.py localhost 8888
```

---

## Uso Basico

Una vez conectado con tu userName, puedes escribir comandos.

Ver ayuda y todos los comandos disponibles:
```
/help
```

Ejemplos de uso:
```
/list                              Ver usuarios conectados
/msg martin Hola!                  Mensaje privado
/send martin archivo.txt           Enviar archivo
/yes 1                             Aceptar descarga
Hola a todos!                      Mensaje publico (sin /)
/quit                              Salir
```

Los archivos descargados se guardan en la carpeta `download/`.

---

## Detener el Servidor

Con Docker:
```bash
docker-compose down
```

Sin Docker: Presiona Ctrl+C en la terminal del servidor.

---

## Solucionar Problemas

Puerto en uso (8888):
```bash
netstat -ano | findstr :8888
taskkill /PID <PID> /F
```

Conexion rechazada:
- Verifica que el servidor esta corriendo
- Verifica IP y puerto (default: localhost:8888)

Docker no inicia:
- Verifica que Docker Desktop esta ejecutandose
- Intenta: `docker-compose build --no-cache`

Python no encontrado:
- Verifica: `python --version`
- Si falla, reinstala Python (marcar "Add to PATH")
- Intenta: `python3 client/client.py localhost 8888`

---

## Siguiente Paso

Lee README.md para documentacion de protocolo y especificaciones tecnicas.
Lee doc/protocolo.md para detalles del protocolo CFTP.
Lee client/README.md para documentacion detallada del cliente.
