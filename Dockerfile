# Dockerfile para CFTP Server
FROM gcc:latest

WORKDIR /app

# Copiar código fuente
COPY server/src /app/src
COPY server/include /app/include
COPY server/Makefile /app/Makefile

# Compilar
RUN make clean && make

# Puerto del servidor
EXPOSE 8888

# Comando por defecto
CMD ["./server", "8888"]
