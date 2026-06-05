CC = gcc
CFLAGS = -Wall -Wextra -O2
LIBS =

# Detección portable de Sistema Operativo
ifeq ($(OS),Windows_NT)
    LIBS += -lws2_32
    TARGET = server.exe
    CLEAN_CMD = del /q src\*.o $(TARGET) 2>nul || exit 0
else
    LIBS +=
    TARGET = server
    CLEAN_CMD = rm -f src/*.o $(TARGET)
endif

SRC = src/main.c src/client_mgr.c src/transfer_mgr.c
OBJ = $(SRC:.c=.o)

all: $(TARGET)

$(TARGET): $(OBJ)
	$(CC) $(CFLAGS) -o $(TARGET) $(OBJ) $(LIBS)

%.o: %.c
	$(CC) $(CFLAGS) -c $< -o $@

clean:
	$(CLEAN_CMD)
